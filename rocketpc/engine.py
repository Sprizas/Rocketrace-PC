"""Pure, monotonic-time state machine shared by live capture and replay."""

from enum import StrEnum

from .model import Plan
from .model import Screen as S
from .pilot import Pilot
from .recovery import Approach
from .stats import Stats


class State(StrEnum):
    FIND = "Find entrance"
    WALK = "Walk backwards"
    START = "Start race"
    LOAD = "Loading"
    READY = "Countdown"
    FLY = "Flying"
    END = "End race"
    YES = "Confirm exit"
    WAIT = "Await rewards"
    REWARD = "Receiving rewards"
    RETURN = "Return to lobby"
    RECOVER = "Recovering"
    STOP = "Stopped"


class Engine:
    def __init__(self, cfg, stats=None):
        self.cfg = cfg.validate()
        self.stats = stats or Stats()
        self.state = State.FIND
        self.last = self.changed = self.cycle = self.start = self.maximum = None
        self.last_screen = None
        self.stable = self.observed = 0.0
        self.pending = None
        self.action_at = -100
        self.attempt = 0
        self.entered = False
        self.finish = False
        self.reward = False
        self.reason = ""
        self.approach = Approach(cfg)
        self.pilot = Pilot(cfg)
        self.exit_owned = False
        self.button = None

    def stop(self, reason="Stopped"):
        self.state = State.STOP
        self.reason = reason
        return Plan(reason=reason)

    def set(self, state, t):
        if self.state != state:
            self.state = state
            self.changed = t

    def action(self, t, state, v):
        if self.state != state:
            self.attempt = 0
            self.action_at = -100
            self.set(state, t)
        if not v.button or t - self.action_at < (2.6 if state == State.END else 1.6):
            return Plan()
        if self.attempt >= 3:
            return self.stop("Button did not respond. Check the game window.")
        if self.attempt:
            self.stats.recoveries += 1
        self.attempt += 1
        self.action_at = t
        return Plan(click=v.button, reason=state.value)

    def complete(self, t):
        if self.entered:
            self.stats.record(
                t - self.cycle,
                None if self.maximum is None else self.maximum - self.start,
            )
        self.start = self.maximum = self.pending = None
        self.cycle = t
        self.entered = self.finish = self.reward = self.exit_owned = False
        self.approach = Approach(self.cfg)
        self.pilot = Pilot(self.cfg)
        if not self.cfg.restart:
            self.stop("Automatic restart is off")
        else:
            self.set(State.FIND, t)

    def step(self, t, v, latency=0.0):
        if self.state == State.STOP:
            return Plan()
        if self.last is None:
            self.cycle = self.changed = t
        else:
            if t <= self.last:
                return Plan()
            self.stats.runtime += t - self.last
        s = v.screen
        gap = self.last is None or t - self.last > 0.22
        if s != self.last_screen:
            self.observed = t
        if gap or s != self.last_screen:
            self.stable = t
            self.button = None
        self.last = t
        self.last_screen = s
        visible = t - self.stable
        if s != S.LOBBY:
            self.approach.interrupt(t)
        if gap or s != S.FLIGHT or v.gauge.level != 12 or v.gauge.confidence < 0.84:
            self.pending = None
        if s == S.UNKNOWN:
            if t - self.observed > 60:
                return self.stop("No recognizable game screen for 60 s")
            if t - self.observed > 10 and self.state != State.RECOVER:
                self.stats.recoveries += 1
                self.set(State.RECOVER, t)
            return Plan(reason="Waiting for visible HUD")
        if s == S.DIALOG:
            # Never answer a dialog the operator opened.
            if self.exit_owned and not self.finish and visible >= 0.045:
                return self.action(t, State.YES, v)
            return Plan(reason="Checking exit dialog")
        if s in (S.FINISH, S.RETURN, S.REWARDS):
            if s == S.REWARDS:
                self.set(State.REWARD, t)
                if visible >= 0.04:
                    self.reward = True
            else:
                self.set(State.WAIT, t)
            self.finish = True
            self.exit_owned = False
            return Plan()
        if s in (S.MENU, S.LOBBY):
            if self.entered or self.finish:
                # A flash of the lobby precedes rewards in the PC footage.
                # If the reveal was missed, require a sustained clear return.
                self.set(State.RETURN, t)
                if visible < (0.056 if self.reward else 3.5):
                    return Plan()
                if s == S.MENU and not v.button and not v.tooltip:
                    return Plan()
                self.complete(t)
                if self.state == State.STOP:
                    return Plan()
            if s == S.MENU:
                if not v.button:
                    self.button = None
                    if v.tooltip and t - self.observed > 0.13:
                        return Plan(
                            park=(int(v.width * 0.83), 402), reason="Clear tooltip"
                        )
                    return Plan()
                if self.button is None or abs(self.button[1] - v.button[1]) > 5:
                    self.button = v.button
                    return Plan()
                if visible < 0.055:
                    return Plan()
                plan = self.action(t, State.START, v)
                if plan.click and self.start is None:
                    self.start = t
                return plan
            if self.start is not None:
                if t - self.start < 7:
                    return Plan()
                self.start = None
                self.stats.recoveries += 1
            if visible < 0.07:
                return Plan()
            self.set(State.WALK, t)
            n = self.approach.used
            plan = self.approach.step(t)
            if plan is None:
                return self.stop(
                    "Entrance retry limit reached. Reposition near the pad."
                )
            if n and self.approach.used > n:
                self.stats.recoveries += 1
            return plan
        if s == S.LOADING:
            self.set(State.LOAD, t)
            if t - self.observed > 75:
                return self.stop("Loading timeout")
            return Plan()
        if s == S.READY:
            if not self.entered:
                self.entered = True
                if self.start is None:
                    self.start = t
            self.set(State.READY, t)
            if t - self.observed > 30:
                return self.stop("Countdown timeout")
            return Plan()
        if s == S.FLIGHT:
            if self.finish:
                return Plan()
            if not self.entered:
                self.entered = True
                if self.start is None:
                    self.start = t
            if self.maximum is None:
                self.set(State.FLY, t)
                if v.gauge.level == 12 and v.gauge.confidence >= 0.84 and v.button:
                    if self.pending is None:
                        self.pending = t
                    elif t - self.pending >= 0.045:
                        self.maximum = t
                        self.exit_owned = True
                        return self.action(t, State.END, v)
                return self.pilot.step(t, v, latency)
            # Ignore a fading confirmation. Retry only on a fresh, complete HUD.
            if self.state == State.YES and t - self.action_at < 2:
                return Plan()
            if self.exit_owned and v.gauge.level == 12 and v.gauge.confidence >= 0.84:
                return self.action(t, State.END, v)
        return Plan()
