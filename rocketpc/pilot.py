"""Frame-time tracking and digital steering. No timers enqueue key presses."""

from dataclasses import dataclass
from math import exp, hypot

from .model import Mark, Plan


def limit(x, b):
    return max(-b, min(b, x))


@dataclass
class Track:
    mark: Mark
    seen: float
    vx: float = 0
    vy: float = 0
    growth: float = 0
    hits: int = 1

    def predict(self, t):
        dt = min(0.22, max(0, t - self.seen))
        return self.mark.x + self.vx * dt, self.mark.y + self.vy * dt

    def update(self, z, t):
        dt = max(0.008, t - self.seen)
        a = 1 - exp(-dt / 0.097)
        self.vx += a * (limit((z.x - self.mark.x) / dt, 620) - self.vx)
        self.vy += a * (limit((z.y - self.mark.y) / dt, 620) - self.vy)
        self.growth += a * (limit((z.r - self.mark.r) / dt, 360) - self.growth)
        self.mark = z
        self.seen = t
        self.hits += 1


def associate(old, marks, t):
    pool = [p for p in old if t - p.seen < 0.19]
    out = []
    for z in marks:

        def cost(p):
            x, y = p.predict(t)
            return hypot(x - z.x, y - z.y) + 1.4 * abs(
                p.mark.r + p.growth * (t - p.seen) - z.r
            )

        options = [
            p for p in pool if p.mark.kind == z.kind and 0.41 < z.r / p.mark.r < 2.5
        ]
        p = min(options, key=cost, default=None)
        if p and cost(p) < 16 + 0.52 * z.r + min(43, (t - p.seen) * 260):
            pool.remove(p)
            p.update(z, t)
        else:
            p = Track(z, t)
        out.append(p)
    return out + pool


class Pilot:
    def __init__(self, cfg):
        self.cfg = cfg
        self.rings = []
        self.hazards = []
        self.lock = None
        self.ship = None
        self.last = None
        self.axes = [0, 0]
        self.error = [0.0, 0.0]
        self.flip = [-1.0, -1.0]
        self.hp = 3
        self.hurt_until = 0

    def step(self, t, v, latency):
        dt = 0.033 if self.last is None else min(0.16, t - self.last)
        self.last = t
        horizon = min(0.21, max(0, latency) + dt * 0.55 + self.cfg.latency_ms / 1000)
        if v.hp is not None:
            if v.hp < self.hp:
                self.hurt_until = t + 0.85
            self.hp = v.hp
        if v.player:
            if self.ship is None or t - self.ship.seen > 0.25:
                self.ship = Track(v.player, t)
            else:
                self.ship.update(v.player, t)
        self.rings = associate(self.rings, v.rings, t)
        self.hazards = associate(self.hazards, v.hazards, t)
        if self.ship is None or t - self.ship.seen > 0.19 or self.hp == 0:
            self.axes = [0, 0]
            self.error = [0, 0]
            self.lock = None
            return Plan(reason="Reacquiring rocket")
        px, py = self.ship.predict(t + horizon * 0.55)

        # Perspective: distant hoops project near the horizon above the
        # avatar. The desired center converges to the hull as radius grows.
        def offset(track, lead):
            x, y = track.predict(t + lead)
            r = max(0, track.mark.r + lead * track.growth)
            depth = min(1.0, r / 115)
            aim_y = py * depth + (py * 0.38 + 108) * (1 - depth)
            return x - px, y - aim_y

        danger = []
        risk = (
            self.cfg.avoidance
            / 100
            * (1 + 0.19 * (3 - self.hp) + 0.25 * (t < self.hurt_until))
        )
        for p in self.hazards:
            if p.hits < 2 and p.mark.r < 36:
                continue
            dx, dy = offset(p, horizon + 0.07)
            extent = (p.mark.r + 22 + max(0, p.growth) * 0.09) * risk
            if extent > 0:
                danger.append((dx, dy, extent))
        best = -1e9
        choice = None
        for p in self.rings:
            z = p.mark
            if (
                z.r > 125
                or p.growth < -75
                or (t - p.seen > 0.105 and p is not self.lock)
            ):
                continue
            dx, dy = offset(p, horizon)
            radius = z.r + max(0, p.growth) * horizon
            eta = min(1.6, max(0.03, (118 - radius) / max(48.0, p.growth * 1.6)))
            reach = 42 + eta * 188
            miss = max(0, hypot(dx, dy) - radius * 0.64)
            if miss > reach or (radius > 97 and miss > 50):
                continue
            cost = miss / (reach + 0.1)
            blocked = sum(
                max(0, 1 - hypot(hx - dx, hy - dy) / r) for hx, hy, r in danger
            )
            value = (
                1.5 * z.quality
                + min(1.45, z.r / 38)
                + 0.4 * min(p.hits / 4, 1)
                + 0.46 * (p is self.lock)
                - cost * 2.7
                - blocked * 2.8
                - (t - p.seen) * 7
            )
            if value > best and value > 0.25:
                best, choice = value, p
        self.lock = choice
        if choice:
            dx, dy = offset(choice, horizon)
            reason = "Tracking ring"
        else:
            dx, dy = (v.width / 2 - px) * 0.58, (332 - py) * 0.58
            reason = "Recenter"
        evade = False
        for x, y, r in sorted(danger, key=lambda h: h[2], reverse=True):
            if hypot(x, y) > r * 1.55 or hypot(x - dx * 0.4, y - dy * 0.4) > r * 1.38:
                continue
            # Pick the shorter escape around a cloud. Always choose a
            # direction even for a collision exactly on the centerline.
            if abs(x) > abs(y) * 1.3:
                dx = -max(58, r) if x > 0 else max(58, r)
            else:
                dy = -max(58, r) if y >= 0 else max(58, r)
            reason = "Avoid hazard"
            evade = True
            break
        keys = []
        for i, (delta, negative, positive) in enumerate(
            ((dx, self.cfg.left, self.cfg.right), (dy, self.cfg.up, self.cfg.down))
        ):
            a = 1 if evade else 1 - exp(-dt / 0.043)
            self.error[i] += a * (delta - self.error[i])
            dead = (
                (9 + (0.15 * choice.mark.r if choice else 4)) * 100 / self.cfg.steering
            )
            if not evade and self.axes[i] * self.error[i] > 0:
                dead *= 0.58
            direction = (
                0 if abs(self.error[i]) < dead else (1 if self.error[i] > 0 else -1)
            )
            if not evade and self.axes[i] * direction < 0 and t - self.flip[i] < 0.085:
                direction = 0
            if direction != self.axes[i]:
                self.axes[i] = direction
                if direction:
                    self.flip[i] = t
            if direction:
                keys.append(negative if direction < 0 else positive)
        return Plan(tuple(keys), reason=reason, target=choice.mark if choice else None)
