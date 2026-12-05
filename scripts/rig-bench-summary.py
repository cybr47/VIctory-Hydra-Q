"""Summarise the frame lines of one or more VIctory logs, for A/B runs of the rig profile.

Reads the release build's 5-second frame line (`victory_gpu::host`, "<fps> fps, <ms> ms/frame
(<cpu> preparing: ...; <gpu> on the GPU; ...), <n> draws/frame, dropped <n> draws or
dispatches (<n> being made) and <n> indirect ..."), keeps the lines of the world (draws at
or above --min-draws, past --warmup seconds), and prints one row per log: median and 10th
percentile rendered fps, displayed fps (frame generation), median frame, CPU-preparing and
GPU times, median draws, and the median of draws dropped for want of a pipeline (a character
drawn without skin or hair shows up there; hair itself needs a look at the picture).

Under each row: what ran, from the log's own lines. The run header (build revision, monitor,
cache state and the rig switches; Hydra-Q builds only), the swap chain's size ("presenting to
a window"), DLSS's render and output sizes ("DLSS: upscaling recorded"), and how often the face
relocation pass ran ("CS_DefragHeap_ComputeRelocations since start").

Works from Windows CMD as well as a shell: wildcards are expanded here.

    python scripts\\rig-bench-summary.py bench-logs\\step*.log
    python scripts\\rig-bench-summary.py --json bench-logs\\step2-20261206-201500.log

(`scripts/summarize-frame-log.py` matches an older form of the frame line.)
"""

import argparse
import glob
import json
import re
import sys
from datetime import datetime
from statistics import median

FRAME = re.compile(
    r"(\d+(?:\.\d+)?) fps, (\d+(?:\.\d+)?) ms/frame \((\d+(?:\.\d+)?) preparing:.*?;"
    r" (\d+(?:\.\d+)?) on the GPU;.*?\), (\d+) draws/frame,"
    r" dropped (\d+) draws or dispatches \((\d+) being made\)"
)
SHOWN = re.compile(r"frames shown: (\d+(?:\.\d+)?) fps rendered, (\d+(?:\.\d+)?) fps displayed")
HEADER = re.compile(r"run header: victory (\S+) revision (\S+), console (\S+), monitor (\S+), cache .*? \((.*?)\), switches: (.*)$")
WINDOW = re.compile(r"width=(\d+) height=(\d+) format=\d+ presenting to a window|presenting to a window.*?width=(\d+) height=(\d+)")
DLSS = re.compile(r"render=\[(\d+), (\d+)\] output=\[(\d+), (\d+)\] mode=\"?([A-Za-z]+)")
DEFRAG = re.compile(r"\bdispatches=(\d+)")
TIMESTAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?")

# The switches the rig profile's steps differ by, shown under each row.
RIG = [
    "VICTORY_CONSOLE", "VICTORY_DLSS_MODE", "VICTORY_NATIVE_1440P", "VICTORY_CHARACTER_WAIT",
    "VICTORY_DLSS_PLANES_ORDER", "VICTORY_SHARPEN", "VICTORY_LEAVE_OUT", "VICTORY_FSR_FRAMEGEN",
    "VICTORY_FRAMEGEN", "VICTORY_FRAMEGEN_X", "VICTORY_NAN_SCRUB", "VICTORY_NAN_SCRUB_HOLD",
    "VICTORY_FAST_FLOAT", "VICTORY_HOST_FLOAT", "VICTORY_WATER_LOCAL_PLAIN", "VICTORY_WATER_ALL_WRITE",
    "VICTORY_RIG_STEP",
]


def percentile(values, p):
    values = sorted(values)
    if not values:
        return None
    k = (len(values) - 1) * p / 100
    lo = int(k)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def stamp_of(line):
    stamp = TIMESTAMP.search(line)
    if not stamp:
        return None
    try:
        return datetime.fromisoformat(stamp[0]).timestamp()
    except ValueError:
        return None


def read(path, min_draws, warmup):
    """The world's frame lines of a log, and what the log says ran."""
    rows, displayed, info = [], [], {}
    first = None
    last_kept = False  # whether the latest frame line was kept (its "frames shown" line follows it)
    with open(path, encoding="utf-8-sig", errors="replace") as log:
        for line in log:
            if "run header:" in line and "header" not in info:
                m = HEADER.search(line.rstrip("\n"))
                if m:
                    switches = dict(s.split("=", 1) for s in m[6].split(" ") if "=" in s)
                    info["header"] = {
                        "version": m[1], "revision": m[2], "console": m[3], "monitor": m[4], "cache": m[5],
                        "switches": {k: switches[k] for k in RIG if k in switches},
                    }
                continue
            if "presenting to a window" in line:
                m = WINDOW.search(line)
                if m:
                    w, h = (m[1], m[2]) if m[1] else (m[3], m[4])
                    info["swap_chain"] = f"{w}x{h}"
                continue
            if "DLSS: upscaling recorded" in line:
                m = DLSS.search(line)
                if m:
                    info["dlss"] = f"{m[1]}x{m[2]} -> {m[3]}x{m[4]} ({m[5]})"
                continue
            if "CS_DefragHeap_ComputeRelocations since start" in line:
                m = DEFRAG.search(line)
                if m:
                    info["face_relocation_dispatches"] = int(m[1])
                continue
            m = SHOWN.search(line)
            if m:
                if last_kept:
                    displayed.append(float(m[2]))
                continue
            match = FRAME.search(line)
            if not match:
                continue
            when = stamp_of(line)
            fps, ms, cpu, gpu, draws, dropped, making = match.groups()
            last_kept = False
            if int(draws) < min_draws:
                continue
            if first is None:
                first = when
            if warmup and when is not None and first is not None and when - first < warmup:
                continue
            last_kept = True
            rows.append((float(fps), float(ms), float(cpu), float(gpu), int(draws), int(dropped), int(making)))
    return rows, displayed, info


def summary(path, rows, displayed, info):
    if not rows:
        return {"log": path, "samples": 0, **info}
    col = lambda i: [r[i] for r in rows]
    return {
        "log": path,
        "samples": len(rows),
        "fps_median": round(median(col(0)), 1),
        "fps_p10": round(percentile(col(0), 10), 1),
        "displayed_fps_median": round(median(displayed), 1) if displayed else None,
        "ms_median": round(median(col(1)), 1),
        "ms_max": round(max(col(1)), 1),
        "cpu_preparing_ms_median": round(median(col(2)), 1),
        "gpu_ms_median": round(median(col(3)), 1),
        "draws_median": int(median(col(4))),
        "dropped_median": int(median(col(5))),
        "dropped_max": max(col(5)),
        "samples_at_or_above_15fps": sum(1 for f in col(0) if f >= 15.0),
        **info,
    }


def describe(r):
    parts = []
    h = r.get("header")
    if h:
        parts.append(f"rev {h['revision']}, {h['console']}, monitor {h['monitor']}, cache {h['cache']}")
        if h["switches"]:
            parts.append(" ".join(f"{k.removeprefix('VICTORY_')}={v}" for k, v in h["switches"].items()))
    else:
        parts.append("no run header (stock 60d36c7 build, or the log was cut)")
    if "swap_chain" in r:
        parts.append(f"swap chain {r['swap_chain']}")
    if "dlss" in r:
        parts.append(f"DLSS {r['dlss']}")
    if "face_relocation_dispatches" in r:
        parts.append(f"face relocation ran {r['face_relocation_dispatches']}x")
    return "    " + "; ".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("logs", nargs="+", help="log files; wildcards are expanded here (CMD does not)")
    parser.add_argument("--min-draws", type=int, default=1000, help="frame lines below this are menus or loading")
    parser.add_argument("--warmup", type=float, default=60, help="seconds of world frame lines to skip first")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    paths = []
    for pattern in args.logs:
        found = sorted(glob.glob(pattern))
        if not found:
            print(f"no log matches {pattern}", file=sys.stderr)
        paths.extend(found)
    if not paths:
        print("nothing to summarise: run Play-Rig-5600-3060.cmd first (its logs go to bench-logs\\)", file=sys.stderr)
        return 2
    results = []
    for p in paths:
        try:
            rows, displayed, info = read(p, args.min_draws, args.warmup)
        except OSError as e:
            results.append({"log": p, "samples": 0, "error": str(e)})
            continue
        results.append(summary(p, rows, displayed, info))
    if args.json:
        print(json.dumps(results, indent=2))
        return 0
    head = ["log", "n", "fps med", "fps p10", "shown fps", "ms med", "ms max", "cpu ms", "gpu ms", "draws",
            "dropped med/max", ">=15fps"]
    print(" | ".join(head))
    for r in results:
        if "error" in r:
            print(f"{r['log']} | could not be read: {r['error']}")
            continue
        if not r["samples"]:
            print(f"{r['log']} | no world frame lines (empty, still loading, or under --min-draws {args.min_draws}"
                  f" / --warmup {args.warmup:g} s)")
            print(describe(r))
            continue
        print(" | ".join(str(x) for x in [
            r["log"], r["samples"], r["fps_median"], r["fps_p10"],
            r["displayed_fps_median"] if r["displayed_fps_median"] is not None else "-",
            r["ms_median"], r["ms_max"], r["cpu_preparing_ms_median"], r["gpu_ms_median"], r["draws_median"],
            f"{r['dropped_median']}/{r['dropped_max']}",
            f"{r['samples_at_or_above_15fps']}/{r['samples']}",
        ]))
        print(describe(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
