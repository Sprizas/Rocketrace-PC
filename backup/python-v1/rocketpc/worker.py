"""One synchronous capture → decision → dispatch pipeline. No input queue."""

from dataclasses import replace
from threading import Event, Thread
from time import monotonic

import cv2 as cv

from . import windows as win
from .capture import Capture
from .config import save
from .engine import Engine, State
from .inputs import Controls
from .model import Screen
from .overlay import annotate
from .stats import Stats
from .vision import Vision, normalized


class Runner(Thread):
    def __init__(self, window, cfg, stats, log):
        super().__init__(daemon=True)
        self.window = window
        self.cfg = cfg
        self.stop_event = Event()
        self.controls = None if cfg.dry else Controls(win.Native(window))
        self.stats = Stats() if cfg.dry else replace(stats)
        self.engine = Engine(cfg, self.stats)
        self.log = log
        self.latest = None
        self.status = "Waiting for focus"
        self.preview = True

    def stop(self):
        self.stop_event.set()
        if self.controls:
            try:
                self.controls.close()
            except Exception as exc:
                self.log(f"Key release error · {exc}")

    def watch(self):
        try:
            while not self.stop_event.wait(0.014):
                if not win.focused(self.window) or (
                    self.controls and not self.controls.check()
                ):
                    self.log("Focus or size changed · stopped")
                    break
        except Exception as e:
            self.log(f"Watchdog · {e}")
        finally:
            self.stop()

    def run(self):
        cap = watcher = None
        try:
            if not win.roblox(self.window.pid):
                raise OSError("Refresh the Roblox window list")
            cv.setNumThreads(1)
            cap = Capture(self.log)
            until = monotonic() + 8
            while not win.focused(self.window):
                if self.stop_event.wait(0.04):
                    return
                if monotonic() > until:
                    raise TimeoutError("Focus Roblox and press F8")
            watcher = Thread(target=self.watch, daemon=True)
            watcher.start()
            vision = Vision(self.cfg.rings)
            last = None
            rate = 0
            count = 0
            preview = 0
            start = saved = recent = monotonic()
            while not self.stop_event.is_set():
                t = monotonic()
                rect = win.bounds(self.window)
                image = cap.grab(rect)
                if image is None:
                    self.stop_event.wait(0.006)
                    continue
                if not win.focused(self.window) or rect != win.bounds(self.window):
                    break
                if monotonic() - t > 0.16:
                    if self.controls:
                        self.controls.release()
                    if monotonic() - recent > 4:
                        raise TimeoutError("Screen capture stalled")
                    continue
                frame = normalized(image)
                v = vision.read(frame)
                lag = monotonic() - t
                # Slow, input-free transitions are harmless. Never let a stale
                # observation authorize a walk, steering, cursor move or click.
                if lag > 0.125 and v.screen in (
                    Screen.LOBBY,
                    Screen.MENU,
                    Screen.FLIGHT,
                    Screen.DIALOG,
                ):
                    if self.controls:
                        self.controls.release()
                    if monotonic() - recent > 4:
                        raise TimeoutError(
                            "Frame too old. Lower the client resolution."
                        )
                    continue
                recent = t
                plan = self.engine.step(t, v, lag)
                if self.stop_event.is_set():
                    break
                if self.controls:
                    self.controls.apply(plan, v, rect, t)
                new = (self.engine.state, v.gauge.level)
                if last != new or plan.click:
                    desc = self.engine.state.value + "  ·  " + v.screen.value
                    if v.gauge.level > 1:
                        desc += f"  ·  ×{v.gauge.level}"
                    if plan.click:
                        desc += (
                            "  ·  preview " if self.cfg.dry else "  ·  click "
                        ) + str(plan.click)
                    self.log(desc)
                last = new
                if self.engine.state == State.STOP:
                    self.log(self.engine.reason)
                    break
                count += 1
                if t - start >= 0.65:
                    rate = count / (t - start)
                    start = t
                    count = 0
                self.status = self.engine.state.value
                if t - preview > 0.095:
                    preview = t
                    img = annotate(frame, v, plan) if self.preview else None
                    self.latest = (
                        img,
                        self.status,
                        rate,
                        v,
                        plan,
                        self.stats.display(),
                    )
                if not self.cfg.dry and t - saved >= 5:
                    save("stats.json", self.stats)
                    saved = t
                self.stop_event.wait(max(0, 1 / self.cfg.fps - (monotonic() - t)))
        except Exception as e:
            self.log(f"{type(e).__name__} · {e}")
        finally:
            self.stop()
            if watcher:
                watcher.join(0.25)
            self.status = "Stopped"
            if not self.cfg.dry:
                try:
                    save("stats.json", self.stats)
                except OSError as e:
                    self.log(f"Statistics write failed · {e}")
            if cap:
                try:
                    cap.close()
                except Exception as e:
                    self.log(f"Capture cleanup · {e}")
            self.log("Stopped")
