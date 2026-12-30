from .model import Plan


class Approach:
    """A missing menu can never create an unlimited run of S pulses."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.used = 0
        self.until = None
        self.retry = 0

    def interrupt(self, t):
        if self.until is not None:
            self.retry = t + self.cfg.settle_ms / 1000
            self.until = None

    def step(self, t):
        if self.until is not None and t >= self.until:
            self.interrupt(t)
        if self.until is None:
            if t < self.retry:
                return Plan(reason="Waiting for menu")
            if self.used >= self.cfg.attempts:
                return None
            self.used += 1
            self.until = t + self.cfg.walk_ms / 1000
        return Plan(
            (self.cfg.back,),
            reason=f"Backwards {self.used}/{self.cfg.attempts}",
            until=self.until,
        )
