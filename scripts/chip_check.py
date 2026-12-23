"""Is the graphics chip safe to use? (planning/TWO_WEEK_PLAN.md, R1)

Detects every past clip again on the chosen chip, one after the other without
a pause, and writes down for each clip how long it took, how the detections
differ from the saved ones, the memory in use and any heat warning from
macOS. Stops starting new clips after ``--work-min`` minutes; a re-run picks
up where it stopped. ``check_answers.py --dets`` then shows whether any
answer changed.

Usage (isolated, it reads downloaded video)::

    .venv/bin/python -I scripts/chip_check.py --videos DIR [DIR ...] --out runs/chip_dets
"""
from __future__ import annotations

import argparse
import json
import resource
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.tracking import Detections, _iou, detect_clip  # noqa: E402

DETECTOR = ROOT.parent / "scenelog-data/models/detector/yolox_s.onnx"
OLD = [ROOT / "runs/gate_dets", ROOT / "runs/bay_dets"]
PHASE1 = [ROOT / "runs/dev_rules", ROOT / "runs/test_rules"]


def difference(old: Detections, new: Detections) -> dict:
    """Pair boxes of the same frame and class that overlap by 90% or more."""
    by_time: dict[float, list] = {}
    for r in new.rows:
        by_time.setdefault(round(float(r[0]), 2), []).append(r)
    same, worst_score, worst_px = 0, 0.0, 0.0
    for r in old.rows:
        near = [n for n in by_time.get(round(float(r[0]), 2), []) if n[1] == r[1]]
        if not near:
            continue
        boxes = np.array([n[3:7] for n in near])
        k = int(np.argmax(_iou(r[3:7], boxes)))
        if _iou(r[3:7], boxes)[k] >= 0.9:
            same += 1
            worst_score = max(worst_score, abs(float(near[k][2] - r[2])))
            worst_px = max(worst_px, float(np.abs(boxes[k] - r[3:7]).max()))
    return {"old": len(old.rows), "new": len(new.rows), "same": same,
            "worst_score": round(worst_score, 4), "worst_px": round(worst_px, 2)}


def heat() -> str:
    text = subprocess.run(["pmset", "-g", "therm"], capture_output=True, text=True).stdout
    quiet = all("No " in line for line in text.splitlines() if line.strip())
    return "none" if quiet else text.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--chip", default="graphics")
    ap.add_argument("--work-min", type=float, default=40.0)
    ap.add_argument("--clips", nargs="*")
    ap.add_argument("--max-seconds", type=float, help="only the start of each clip (a quick look)")
    args = ap.parse_args()
    import os

    os.environ["SCENELOG_CHIP"] = args.chip
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    names = {p.stem for d in OLD for p in d.glob("*.npz") if not p.name.endswith(".view.npz")}
    names |= {p.parent.name for d in PHASE1 for p in d.glob("*/tracks.npz")}
    clips = args.clips or sorted(names)
    start, left = time.perf_counter(), 0
    log = out / "log.jsonl"
    for clip in clips:
        f = out / f"{clip}.npz"
        if f.exists():
            continue
        if time.perf_counter() - start > args.work_min * 60:
            left += 1
            continue
        video = next(p for d in args.videos for p in Path(d).glob(f"{clip}*.avi"))
        dets, info, secs = detect_clip(str(video), str(DETECTOR), 5.0, args.max_seconds)
        dets.save(f)
        row = {"clip": clip, "minute": round((time.perf_counter() - start) / 60, 1), "seconds": round(secs, 1),
               "video_s": round(len(dets.frame_times) / 5.0, 1), "heat": heat(),
               "memory_gb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2)}
        old = next((d / f.name for d in OLD if (d / f.name).exists()), None)
        if old and not args.max_seconds:
            row |= difference(Detections.load(old), dets)
        with open(log, "a") as fh:
            fh.write(json.dumps(row) + "\n")
        print(json.dumps(row), flush=True)
    print(f"worked {(time.perf_counter() - start) / 60:.1f} min; {left} clips left", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
