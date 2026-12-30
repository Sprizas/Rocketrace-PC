"""Only the latest plan exists. A watchdog may revoke it at any time."""

import threading
import time


class Controls:
    def __init__(self, device, clock=time.monotonic):
        self.device = device
        self.clock = clock
        self.lock = threading.RLock()
        self.held = set()
        self.closed = False
        self.deadline = 0
        self.rect = None
        self.parked = False

    def release(self, keep=()):
        with self.lock:
            errors = []
            for key in list(self.held):
                if key not in keep:
                    try:
                        self.device.key(key, False)
                    except Exception as exc:
                        errors.append(exc)
                    else:
                        self.held.remove(key)
            if errors:
                raise errors[0]

    def close(self):
        with self.lock:
            self.closed = True
            self.release()

    def check(self):
        with self.lock:
            if self.closed:
                return False
            if self.rect and not self.device.valid(self.rect):
                self.close()
                return False
            if self.clock() >= self.deadline:
                self.release()
            return True

    def apply(self, plan, view, rect, captured):
        with self.lock:
            if self.closed:
                return
            try:
                now = self.clock()
                self.rect = rect
                self.deadline = min(
                    captured + 0.18,
                    plan.until if plan.until is not None else float("inf"),
                )
                if now >= self.deadline or (plan.click and now - captured > 0.125):
                    self.release()
                    return
                if not self.device.valid(rect):
                    raise OSError("Focus or window geometry changed")
                self.release(plan.keys)
                for key in plan.keys:
                    if key not in self.held:
                        if not self.device.valid(rect):
                            raise OSError("Lost focus")
                        self.held.add(key)
                        self.device.key(key, True)
                if plan.click and plan.click != view.button:
                    raise ValueError("Unverified click")
                point = plan.click or plan.park
                if point and (plan.click or not self.parked):
                    left, top, right, bottom = rect
                    x = left + round(point[0] * (right - left) / view.width)
                    y = top + round(point[1] * (bottom - top) / view.height)
                    if not (left < x < right and top < y < bottom):
                        raise ValueError("Outside selected client")
                    self.device.pointer(x, y, bool(plan.click), rect)
                self.parked = bool(plan.park)
            except Exception:
                self.close()
                raise
