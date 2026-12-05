"""Summarise the frame lines of one or more VIctory logs, for A/B runs of the rig profile.

Reads the release build's 5-second frame line (`victory_gpu::host`, "<fps> fps, <ms> ms/frame
(<cpu> preparing: ...; <gpu> on the GPU; ...), <n> draws/frame, dropped <n> draws or
dispatches (<n> being made) and <n> indirect ..."), keeps the lines of the world (draws at
or above --min-draws, past --warmup seconds), and prints one row per log: median and 10th
percentile fps, median frame, CPU-preparing and GPU times, median draws, and the median of
draws dropped for want of a pipeline (a character drawn without skin or hair shows up there).

    python scripts/rig-bench-summary.py bench-logs/step0-*.log bench-logs/step1-*.log
    python scripts/rig-bench-summary.py --json bench-logs/step2-20261206-201500.log

(`scripts/summarize-frame-log.py` matches an older form of the frame line.)
"""

import argparse
import glob
import json
import re
from datetime import datetime
from statistics import median

FRAME = re.compile(
    r"(\d+(?:\.\d+)?) fps, (\d+(?:\.\d+)?) ms/frame \((\d+(?:\.\d+)?) preparing:.*?;"
    r" (\d+(?:\.\d+)?) on the GPU;.*?\), (\d+) draws/frame,"
    r" dropped (\d+) draws or dispatches \((\d+) being made\)"
)
TIMESTAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z?")


def percentile(values, p):
    values = sorted(values)
    if not values:
        return None
    k = (len(values) - 1) * p / 100
    lo = int(k)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def read(path, min_draws, warmup):
    rows = []
    first = None
    with open(path, encoding="utf-8-sig", errors="replace") as log:
        for line in log:
            match = FRAME.search(line)
            if not match:
                continue
            stamp = TIMESTAMP.search(line)
            when = None
            if stamp:
                try:
                    when = datetime.fromisoformat(stamp[0].rstrip("Z")).timestamp()
                except ValueError:
                    when = None
            fps, ms, cpu, gpu, draws, dropped, making = match.groups()
            if int(draws) < min_draws:
                continue
            if first is None:
                first = when
            if warmup and when is not None and first is not None and when - first < warmup:
                continue
            rows.append((float(fps), float(ms), float(cpu), float(gpu), int(draws), int(dropped), int(making)))
    return rows


def summary(path, rows):
    if not rows:
        return {"log": path, "samples": 0}
    col = lambda i: [r[i] for r in rows]
    return {
        "log": path,
        "samples": len(rows),
        "fps_median": round(median(col(0)), 1),
        "fps_p10": round(percentile(col(0), 10), 1),
        "ms_median": round(median(col(1)), 1),
        "ms_max": round(max(col(1)), 1),
        "cpu_preparing_ms_median": round(median(col(2)), 1),
        "gpu_ms_median": round(median(col(3)), 1),
        "draws_median": int(median(col(4))),
        "dropped_median": int(median(col(5))),
        "dropped_max": max(col(5)),
        "samples_at_or_above_15fps": sum(1 for f in col(0) if f >= 15.0),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("logs", nargs="+", help="log files (wildcards are expanded on Windows too)")
    parser.add_argument("--min-draws", type=int, default=1000, help="frame lines below this are menus or loading")
    parser.add_argument("--warmup", type=float, default=60, help="seconds of world frame lines to skip first")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    paths = [p for pattern in args.logs for p in (sorted(glob.glob(pattern)) or [pattern])]
    results = [summary(p, read(p, args.min_draws, args.warmup)) for p in paths]
    if args.json:
        print(json.dumps(results, indent=2))
        return
    head = ["log", "n", "fps med", "fps p10", "ms med", "ms max", "cpu ms", "gpu ms", "draws", "dropped med/max", ">=15fps"]
    print(" | ".join(head))
    for r in results:
        if not r["samples"]:
            print(f"{r['log']} | 0 world frame lines")
            continue
        print(" | ".join(str(x) for x in [
            r["log"], r["samples"], r["fps_median"], r["fps_p10"], r["ms_median"], r["ms_max"],
            r["cpu_preparing_ms_median"], r["gpu_ms_median"], r["draws_median"],
            f"{r['dropped_median']}/{r['dropped_max']}",
            f"{r['samples_at_or_above_15fps']}/{r['samples']}",
        ]))


if __name__ == "__main__":
    main()
