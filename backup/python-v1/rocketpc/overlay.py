"""Draw diagnostic overlays on a copy of the analysis frame."""

import cv2 as cv


def annotate(image, v, plan):
    img = image.copy()
    for z, col in (
        [(m, (246, 207, 90)) for m in v.rings]
        + [(m, (85, 94, 255)) for m in v.hazards]
        + [(v.player, (255, 205, 202)), (plan.target, (87, 252, 174))]
    ):
        if z:
            p = (int(z.x), int(z.y))
            cv.circle(img, p, int(z.r), col, 2, cv.LINE_AA)
            if z == plan.target and v.player:
                cv.line(img, (int(v.player.x), int(v.player.y)), p, col, 2, cv.LINE_AA)
    if v.gauge.rect:
        a, b, c, d = v.gauge.rect
        cv.rectangle(img, (a, b), (c, d), (68, 249, 163), 2)
    if v.button:
        cv.drawMarker(img, v.button, (25, 230, 255), cv.MARKER_CROSS, 24, 2)
    return img
