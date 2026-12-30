"""Regression check for the specific 3,855-frame PC reference, not a score estimate."""

import argparse
import csv
import statistics
from pathlib import Path


def check(path):
    with open(path, encoding="utf8") as fp:
        rows = list(csv.DictReader(fp))

    def require(ok, message):
        if not ok:
            raise ValueError(message)

    def ts(row):
        return float(row["pts_seconds"])

    require(
        len(rows) == 3855 and all(int(row["frame"]) == i for i, row in enumerate(rows)),
        "Use every frame of the original PC reference",
    )
    require(all(ts(a) <= ts(b) for a, b in zip(rows, rows[1:])), "Unordered timestamps")
    clicks = [row for row in rows if row["proposed_click"]]
    require(
        [row["state"] for row in clicks]
        == ["Start race", "End race", "Confirm exit"] * 2,
        "Unexpected proposed click sequence",
    )
    require(
        all(
            not r["keys"]
            for r in rows
            if r["screen"] in ("Race menu", "Countdown", "Rewards", "End Rocket Race?")
        ),
        "Keys held on a non-flight screen",
    )
    require(
        any(r["screen"] == "Entrance" and r["keys"] == "S" for r in rows), "No approach"
    )
    for index, (lo, hi) in enumerate(((0, 68.4), (68.4, 135))):
        race = [r for r in rows if lo <= ts(r) < hi]
        end = clicks[index * 3 + 1]
        top = next(r for r in race if r["level"] == "12")
        require(ts(top) > (53.25 if index == 0 else 122.08), "Early ×12 detection")
        require(
            end["level"] == "12" and 0.045 - 1e-6 <= ts(end) - ts(top) < 0.25,
            "Invalid exit timing",
        )
        require(any(r["screen"] == "Rewards" for r in race), "Rewards not observed")
        print(
            f"Race {index + 1} · first active ×12 {ts(top):.3f}s · End {ts(end):.3f}s · Yes {ts(clicks[3 * index + 2]):.3f}s"
        )
    flights = [r for r in rows if r["screen"] == "Flight"]
    print(
        f"{len(rows)} frames · {len(flights)} flight observations · {sum(bool(r['player']) for r in flights)} rocket estimates"
    )
    print(
        f"Median flight analysis {statistics.median(float(r['vision_ms']) for r in flights):.2f} ms on this replay host"
    )
    print("These are decisions on existing video. No input was sent.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    check(parser.parse_args().csv)
