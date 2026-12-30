"""Reward progress independent of score, labels and pop-up banners."""

import cv2 as cv
import numpy as np

from .model import Gauge

Y = (np.arange(128) + 0.5) / 128
SLOTS = (0.31, 0.56, 0.875)
GAPS = np.min(abs(Y[:, None] - np.array(SLOTS)), axis=1) > 0.072


def masks(bgr):
    b, g, r = cv.split(bgr)
    lime = (g > 166) & (g > cv.add(r, 12)) & (b < 118)
    gold = (r > 193) & (g > 124) & (r > cv.add(g, 6)) & (b < 150)
    empty = (r < 80) & (b < 96) & (g < 81) & (r > 16) & (b > 12)
    return lime, gold, empty


def measure(crop, rect=()):
    if crop.size == 0:
        return Gauge()
    shaft = cv.resize(crop, (16, 128), interpolation=cv.INTER_LINEAR)[::-1, 3:13]
    green, gold, dark = masks(shaft)
    quality = float((green | gold | dark)[GAPS].mean())
    stars = tuple(bool(gold[abs(Y - pos) < 0.047].mean() > 0.26) for pos in SLOTS)
    # Only follow bottom-connected lime outside the three star icons.
    rows = green.mean(axis=1) > 0.55
    filled = GAPS & rows & (np.cumsum(GAPS & ~rows) <= 3)
    fill = float(Y[filled].max(initial=0))
    level = 1
    for active, threshold, value in zip(stars, (0.21, 0.46, 0.77), (5, 8, 12)):
        if not active or quality < 0.80 or fill < threshold:
            break
        level = value
    return Gauge(level, fill, quality, stars, rect)


def locate(frame, ex, ey, k):
    # Search for a vertical track of the expected width near the detected End button.
    h, w = frame.shape[:2]
    x, y = round(ex + 3.5 * k), round(ey - 221 * k)
    half = round(13 * k)
    d = round(30 * k)
    top = max(0, y - round(159 * k))
    bottom = min(h, y + round(159 * k))
    if x - d < 0 or x + d > w or bottom - top < 210 * k:
        return Gauge()
    lime, gold, dark = masks(frame[top:bottom, x - d : x + d])
    track = lime | gold | dark
    counts = track.mean(axis=0)
    candidates = np.arange(-round(10 * k), round(10 * k) + 1) + d
    profile = np.convolve(counts, np.ones(2 * half - 1) / (2 * half - 1), "same")
    mid = candidates[np.argmax(profile[candidates] - 0.002 * abs(candidates - d))]
    line = track[:, mid - half // 2 : mid + half // 2 + 1].mean(axis=1) > 0.32
    # Close tiny gaps at star outlines, then refine the two rounded ends.
    close = cv.morphologyEx(
        line.astype("uint8")[:, None],
        cv.MORPH_CLOSE,
        np.ones((max(3, round(6 * k)), 1), "uint8"),
    ).ravel()
    gaps = np.flatnonzero(close == 0)
    center = y - top
    a = int(gaps[gaps < center].max(initial=-1)) + 1
    b = int(gaps[gaps >= center].min(initial=len(line)))
    # Dark scenery may join one cap. Estimate that end from the opposite
    # cap and the measured UI scale, then still require a valid inner shaft.
    if abs(b - center - 127 * k) > 10 * k:
        b = center + round(127 * k)
    if not -10 * k <= a - center + 127 * k <= 22 * k:
        a = center - round(127 * k)
    if not 228 * k <= b - a <= 278 * k:
        return Gauge()
    x = int(mid + x - d)
    box = (x - half, top + a, x + half, top + b)
    return measure(frame[top + a : top + b, x - half : x + half], box)
