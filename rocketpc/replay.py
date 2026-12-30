"""Offline instrumentation. This module has no Windows/input dependencies."""

import argparse
import csv
import time
from pathlib import Path

import cv2 as cv

from .config import Config
from .engine import Engine
from .vision import Vision, normalized


def replay(video, csv_path=None, stride=1, preview=False):
    import av

    window = None
    if preview:
        from .viewer import Viewer

        window = Viewer()
    cv.setNumThreads(1)
    cfg = Config(dry=True)
    engine = Engine(cfg)
    vision = Vision()
    prev = None
    start = time.perf_counter()
    count = 0
    file = open(csv_path, "w", newline="", encoding="utf8") if csv_path else None
    if file:
        writer = csv.writer(file)
        writer.writerow(
            "frame pts_seconds screen state level fill confidence hp player rings hazards target keys proposed_click vision_ms".split()
        )
    try:
        with av.open(str(video)) as container:
            stream = container.streams.video[0]
            stream.codec_context.thread_count = 3
            for i, f in enumerate(container.decode(stream)):
                if i % stride:
                    continue
                if f.pts is None:
                    raise ValueError("Missing source frame timestamp")
                t = float(f.pts * f.time_base)
                im = f.to_ndarray(format="bgr24")
                before = time.perf_counter()
                frame = normalized(im)
                v = vision.read(frame)
                plan = engine.step(t, v)
                ms = (time.perf_counter() - before) * 1e3
                key = (engine.state, v.gauge.level)
                if key != prev or plan.click:
                    print(
                        f"{t:8.3f}s  {engine.state:22} x{v.gauge.level:<2} {plan.click or ''}",
                        flush=True,
                    )
                    prev = key
                if file:
                    writer.writerow(
                        [
                            i,
                            f"{t:.6f}",
                            v.screen,
                            engine.state,
                            v.gauge.level,
                            round(v.gauge.fill, 3),
                            round(v.gauge.confidence, 3),
                            v.hp,
                            v.player,
                            len(v.rings),
                            len(v.hazards),
                            plan.target,
                            "+".join(plan.keys),
                            plan.click,
                            round(ms, 2),
                        ]
                    )
                count += 1
                if window and not window.show(t, frame, v, plan, engine.state):
                    break
    finally:
        if window:
            window.close()
        if file:
            file.close()
    print(
        f"{count} frames in {time.perf_counter() - start:.1f}s. Replay proposals only. Last state: {engine.state}"
    )
    return engine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--stride", type=int, default=1)
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Watch annotated frames at analysis speed. Close to stop.",
    )
    args = parser.parse_args()
    if args.stride < 1:
        parser.error("Stride must be positive")
    if args.csv and args.video.resolve() == args.csv.resolve():
        parser.error("Choose a separate output file")
    replay(args.video, args.csv, args.stride, args.preview)


if __name__ == "__main__":
    main()
