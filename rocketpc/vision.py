"""PC-specific HUD anchors. No fixed screen click positions."""

from functools import lru_cache
from pathlib import Path

import cv2 as cv
import numpy as np

from . import gauge
from .model import Screen as S
from .model import View
from .objects import scan

BASE = Path(__file__).with_name("assets")
SCALES = (
    1.0,
    0.96,
    1.04,
    0.91,
    1.09,
    0.86,
    1.15,
    0.80,
    1.22,
    0.74,
    1.3,
    0.68,
    1.38,
    0.62,
)


@lru_cache(None)
def template(name, k):
    src = cv.imdecode(
        np.frombuffer((BASE / (name + ".png")).read_bytes(), np.uint8),
        cv.IMREAD_GRAYSCALE,
    )
    return cv.resize(src, None, fx=k, fy=k, interpolation=cv.INTER_LINEAR)


def normalized(frame):
    h, w = frame.shape[:2]
    if h == 536:
        return np.ascontiguousarray(frame[:, :, :3])
    return cv.resize(
        frame[:, :, :3],
        (round(w * 536 / h), 536),
        interpolation=cv.INTER_AREA if h > 536 else cv.INTER_LINEAR,
    )


def match(gray, name, x, y, k, dx=12, dy=12):
    t = template(name, k)
    h, w = t.shape
    left = max(0, round(x - w / 2 - dx))
    top = max(0, round(y - h / 2 - dy))
    a = gray[top : round(y + h / 2 + dy), left : round(x + w / 2 + dx)]
    if a.shape[0] < h or a.shape[1] < w:
        return 0, 0, 0
    _, score, _, (u, v) = cv.minMaxLoc(cv.matchTemplate(a, t, cv.TM_CCOEFF_NORMED))
    return score, left + u + w // 2, top + v + h // 2


def color(frame, x, y, k, green):
    dx = round(41 * k)
    dy = round(13 * k)
    ar = frame[max(0, y - dy) : y + dy, max(0, x - dx) : x + dx]
    if not ar.size:
        return False
    return (
        cv.countNonZero(
            cv.inRange(
                ar,
                (0, 157, 12) if green else (15, 0, 136),
                (140, 255, 207) if green else (179, 111, 255),
            )
        )
        > 0.19 * ar.shape[0] * ar.shape[1]
    )


def hearts(frame, k):
    n = 0
    for i in [-1, 0, 1]:
        x = int(frame.shape[1] / 2 + 58 * k * i)
        y = round(536 - 35 * k)
        r = round(15 * k)
        roi = frame[y - r : y + r, x - r : x + r]
        if cv.countNonZero(cv.inRange(roi, (0, 0, 128), (109, 105, 255))) > r * r:
            n += 1
    return n


class Vision:
    def __init__(self, sensitivity=100):
        self.k = 1.0
        self.sensitivity = sensitivity
        self.launched = False
        self.last = S.UNKNOWN
        self.ticks = 0

    def read(self, im):
        self.ticks += 1
        g = cv.cvtColor(im, cv.COLOR_BGR2GRAY)
        w = g.shape[1]
        m = w // 2
        v = View(width=w)

        def done(s, k, button=None):
            if s == S.FLIGHT:
                self.launched = True
            if s in (S.MENU, S.LOBBY, S.LOADING, S.RETURN, S.REWARDS, S.FINISH):
                self.launched = False
            v.screen = self.last = s
            self.k = k
            v.button = button
            return v

        # Skip the full template bank during the white/black teleport flash.
        # The loading headline must still be matched on each frame.
        if np.ptp(g[::5, ::5]) < 14:
            return done(S.UNKNOWN, self.k)
        if (
            self.last == S.LOADING
            and match(g, "loading", m, 111, self.k, 18, 44)[0] > 0.61
        ):
            return done(S.LOADING, self.k)
        scales = (self.k,) + tuple(k for k in SCALES if k != self.k)

        # Fast negative tests prevent a background of moving balloons from
        # requiring a full multiscale UI search every frame.
        def pink(region):
            return cv.countNonZero(cv.inRange(region, (36, 0, 149), (178, 72, 255)))

        partial = None
        if pink(im[295:410, m + 10 : m + 215]) > 370:
            for k in scales:
                c, x, y = match(g, "no", m + 84 * k, 268 + 83 * k, k, 14, 16)
                if c < 0.61:
                    continue
                t, _, _ = match(g, "confirm", x - 84 * k, y - 173 * k, k, 18, 19)
                a, u, b = match(g, "yes", x - 169 * k, y, k, 16, 14)
                if (
                    t > 0.56
                    and a > 0.57
                    and color(im, u, b, k, True)
                    and color(im, x, y, k, False)
                ):
                    return done(S.DIALOG, k, (u, b))
                if t > 0.54:
                    partial = k
        if partial:
            return done(S.DIALOG, partial)
        if pink(im[458:, w - 152 :]) > 230:
            for k in scales:
                c, x, y = match(g, "end", w - 57 * k, 536 - 33 * k, k, 18, 13)
                if c < 0.63 or not color(im, x, y, k, False):
                    continue
                bar = gauge.locate(im, x, y, k)
                if bar.confidence < 0.74:
                    continue
                v.gauge = bar
                v.hp = hearts(im, k)
                if bar.fill < 0.026 and not self.launched:
                    score = match(g, "ready", 163 * k, 262, k, 32, 28)[0]
                    zero = match(g, "zero", m, 62 * k, k, 4, 8)[0]
                    if zero > 0.72 or (
                        zero > 0.56
                        and (
                            score > 0.52
                            or match(g, "wasd", 163 * k, 268 + 115 * k, k, 28, 32)[0]
                            > 0.58
                        )
                    ):
                        return done(S.READY, k)
                v.player, v.rings, v.hazards = scan(im, self.sensitivity)
                return done(S.FLIGHT, k, (x, y))
        # Never treat a dim menu behind the reveal as actionable.
        dim = g[155:393:4, m - 188 : m + 188 : 4].mean() < 171
        if dim:
            for k in scales:
                if match(g, "reward", m, 268 - 82 * k, k, 15, 20)[0] > 0.53:
                    return done(S.REWARDS, k)
        if np.count_nonzero(g[170:374:3, m - 175 : m + 175 : 3] > 220) > 2850:
            for k in scales:
                c, x, y = match(g, "menu", m - 142 * k, 268 - 153 * k, k, 19, 21)
                if c < 0.57:
                    continue
                u, b = round(x + 141 * k), round(y + 272 * k)
                if not 0 < b < 527:
                    continue
                a, u, b = match(g, "start", u, b, k, 18, 21)
                if a > 0.56 and color(im, u, b, k, True) and not dim:
                    return done(S.MENU, k, (u, b))
                v.tooltip = not dim
                return done(S.MENU, k)
        # In a transition keep searching the most recent UI scale every
        # frame and expand periodically if Roblox resized its interface.
        # No clickable screen depends on this fallback. Interleave extra scales
        # to bound the cost on blank or rapidly moving backgrounds.
        search = (self.k, scales[1 + self.ticks % (len(scales) - 1)])
        for k in search:
            if (
                match(g, "pack", m, 536 - 56 * k, k, 13, 16)[0] > 0.63
                and match(g, "icons", 51 * k, 229, k, 19, 50)[0] > 0.55
            ):
                # The backpack alone also appears in unrelated areas.
                pad = match(g, "pad", m - 287, 365, 1.0, 113, 80)[0]
                cone = match(g, "rocket", m + 292, 294, 1.0, 120, 90)[0]
                local = im[200:482:3, max(0, m - 430) : m + 430 : 3]
                yellow = cv.countNonZero(
                    cv.inRange(local, (0, 150, 185), (74, 255, 255))
                )
                red = cv.countNonZero(cv.inRange(local, (0, 0, 126), (97, 71, 255)))
                if pad > 0.48 or cone > 0.48 or (yellow > 980 and red > 840):
                    return done(S.LOBBY, k)
            for name, screen, x, y, dx, dy in (
                ("loading", S.LOADING, m, 111, 18, 44),
                ("return", S.RETURN, m, 313, 22, 44),
                ("score", S.FINISH, m + 68 * k, 536 - 71 * k, 48, 31),
            ):
                if match(g, name, x, y, k, dx, dy)[0] > 0.61:
                    return done(screen, k)
        return done(S.UNKNOWN, self.k)
