"""Small bounded searches in the central flying corridor. BGR input."""

from math import hypot

import cv2 as cv
import numpy as np

from .model import Mark

ANGLE = np.arange(32) * np.pi / 16
DX = np.cos(ANGLE)
DY = np.sin(ANGLE)
RADIUS = np.array([0.50, 0.68, 0.78, 0.86, 0.94, 1.02, 1.11, 1.21, 1.31])[:, None]
RX = RADIUS * DX
RY = RADIUS * DY


def player(frame):
    m = frame.shape[1] // 2
    x0 = m - 145
    tile = frame[115:445, x0 : m + 145]
    # The fuse is below the hull. It stays brown when a hit or a cosmetic
    # changes the rider's color, even against a white cloud bank.
    mask = cv.inRange(tile, (3, 34, 72), (90, 147, 197))
    b, g, r = cv.split(tile)
    mask[(r < cv.add(g, 20)) | (g < cv.add(b, 12))] = 0
    best = None
    for cnt in cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv.boundingRect(cnt)
        if not (6 <= w < 64 and 10 < h < 85 and y > 40 and cv.contourArea(cnt) > 31):
            continue
        u = x + w // 2
        a = tile[y - 40 : y + 3, max(0, u - 24) : u + 25]
        n = a.size / 3
        purple = cv.countNonZero(cv.inRange(a, (93, 0, 39), (255, 100, 170))) / n
        bright = cv.countNonZero(cv.inRange(a, (170, 154, 148), (255, 255, 255))) / n
        dark = cv.countNonZero(cv.inRange(a, (0, 0, 0), (63, 70, 60))) / n
        if bright < 0.035 or (purple < 0.022 and dark < 0.15):
            continue
        q = (
            min(0.42, purple * 5)
            + min(0.25, bright * 1.7)
            + min(0.23, dark)
            + 0.16
            - abs(u - 145) / 520
        )
        if q > 0.35 and (best is None or q > best.quality):
            best = Mark(x0 + u, 115 + y - 16, 17, min(1, q), "rocket")
    return best


def rings(scene, x0, y0, sensitivity):
    h, w = scene.shape[:2]
    rim = cv.inRange(scene, (201, 175, 141), (255, 255, 255))
    # Angular verification rejects solid clouds, balloons and the score.
    b, g, r = cv.split(scene)
    rim[r > cv.add(b, 15)] = 0
    contours = cv.findContours(rim, cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)[0]
    # The blue diamond markers cut the rim into arcs. Join short gaps
    # and fit a circle to longer arcs instead of centering their boxes.
    closed = cv.morphologyEx(rim, cv.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    contours = list(contours) + list(
        cv.findContours(closed, cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)[0]
    )
    boxes = []
    for cnt in contours:
        x, y, a, d = cv.boundingRect(cnt)
        if 12 <= max(a, d) <= 320 and len(cnt) > 9 and 0.35 * a < d < 2.8 * a:
            (cx, cy), (cw, ch), _ = cv.fitEllipse(cnt)
            if cw > 10 and ch / cw < 1.28 and ch < max(a, d) * 1.75:
                boxes.append((cw + ch, cx, cy))
        if 10 <= a <= 340 and 0.68 * a < d < 1.38 * a:
            boxes.append((a + d, x + a * 0.5, y + d * 0.5))
    if not boxes:
        return []
    geom = np.array(sorted(boxes, reverse=True)[:110], np.float32)
    rad = geom[:, 0, None, None] * 0.25
    ix = (geom[:, 1, None, None] + rad * RX).astype(np.int32)
    iy = (geom[:, 2, None, None] + rad * RY).astype(np.int32)
    valid = (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
    white = (rim[iy.clip(0, h - 1), ix.clip(0, w - 1)] > 0) & valid
    core = white[:, :2].mean(axis=(1, 2))
    votes = white[:, 2:].mean(axis=2)
    peak = votes.argmax(axis=1)
    coverage = white[:, 2:].any(axis=1).mean(axis=1)
    quality = 0.55 * coverage + 0.45 * votes.max(axis=1) - 0.44 * core
    radii = rad[:, 0, 0] * RADIUS[peak + 2, 0]
    found = []
    for i in np.argsort(-quality):
        if quality[i] <= 0.51 - 0.0027 * (sensitivity - 100):
            break
        if core[i] > 0.52 or coverage[i] <= 0.56:
            continue
        x, y = float(geom[i, 1]) + x0, float(geom[i, 2]) + y0
        r = float(radii[i])
        if any(
            hypot(t.x - x, t.y - y) < max(6, r * 0.47) and 0.56 < t.r / r < 1.78
            for t in found
        ):
            continue
        found.append(Mark(x, y, r, float(quality[i])))
    return sorted(found, key=lambda z: z.quality * z.r, reverse=True)[:14]


def obstacles(scene, x0, y0, ship, hoops):
    sample = scene[::6, ::6]
    space = (
        cv.countNonZero(cv.inRange(sample, (0, 0, 0), (70, 55, 59)))
        > sample.size * 0.063
    )
    night = (
        cv.countNonZero(cv.inRange(sample, (78, 0, 0), (255, 158, 138)))
        > sample.size * 0.094
    )
    masks = []
    if space:
        hsv = cv.cvtColor(scene, cv.COLOR_BGR2HSV)
        masks.append(("asteroid", cv.inRange(hsv, (0, 0, 39), (180, 62, 177))))
    elif night:
        stripes = cv.inRange(scene, (148, 149, 150), (255, 255, 255))
        body = cv.bitwise_or(
            cv.inRange(scene, (0, 162, 0), (255, 255, 255)),
            cv.inRange(scene, (0, 0, 169), (95, 102, 255)),
        )
        masks.append(
            (
                "firework",
                cv.morphologyEx(
                    body | stripes, cv.MORPH_CLOSE, np.ones((4, 9), np.uint8)
                ),
            )
        )
    else:
        masks.append(("cloud", cv.inRange(scene, (222, 217, 211), (255, 255, 255))))
    result = []
    for kind, mask in masks:
        for c in cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]:
            x, y, w, h = cv.boundingRect(c)
            if (
                w < 18
                or h < 9
                or w > 245
                or h > 205
                or x == 0
                or x + w >= mask.shape[1]
            ):
                continue
            u = x + w / 2 + x0
            v = y + h / 2 + y0
            if kind == "cloud" and (
                y == 0
                or (
                    w > 94
                    and cv.countNonZero(
                        cv.inRange(
                            scene[y : y + h, x : x + w],
                            (249, 249, 249),
                            (255, 255, 255),
                        )
                    )
                    > 0.49 * w * h
                )
            ):
                continue
            if ship and hypot(ship.x - u, ship.y - v) < max(34, w * 0.65):
                continue
            if any(hypot(r.x - u, r.y - v) < r.r * 0.4 and w > r.r for r in hoops):
                continue
            if kind == "firework":
                if (
                    not 1.65 < w / h < 6
                    or cv.countNonZero(stripes[y : y + h, x : x + w]) < 0.08 * w * h
                ):
                    continue
            elif not 0.56 < w / h < 3.1 or h < 16:
                continue
            density = cv.countNonZero(mask[y : y + h, x : x + w]) / (w * h)
            if density < 0.38:
                continue
            if kind == "cloud":
                # White balloons are small ellipses, clouds have a flatter,
                # irregular silhouette or facets.
                if (
                    (w > 94 and 0.87 < w / h < 1.18 and density > 0.69)
                    or w < 26
                    or (w < h and w < 42)
                    or (w < h * 1.13 and cv.isContourConvex(c))
                ):
                    continue
            result.append(Mark(u, v, (w + h) * 0.25, float(density), kind))
    return sorted(result, key=lambda t: -t.r)[:10]


def scan(frame, sensitivity):
    m = frame.shape[1] // 2
    x0 = max(0, m - 370)
    y0 = 92
    roi = frame[y0:437, x0 : min(frame.shape[1] - 90, m + 370)].copy()
    roi[62:270, max(0, frame.shape[1] - 179 - x0) :] = 0
    ship = player(frame)
    if (
        cv.countNonZero(cv.inRange(frame[353:414, 63:263], (0, 0, 0), (44, 44, 44)))
        > 1050
    ):
        roi[238 - y0 :, : max(0, 270 - x0)] = 0
    hoops = [
        z
        for z in rings(roi, x0, y0, sensitivity)
        if not (
            ship and z.r < 37 and abs(ship.x - z.x) < 32 and -34 < z.y - ship.y < 76
        )
    ]
    danger = obstacles(roi, x0, y0, ship, hoops)
    return ship, hoops, danger
