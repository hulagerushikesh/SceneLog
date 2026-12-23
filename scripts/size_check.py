"""How much does the detector miss, by how tall things are in the picture? (R2)

Compares saved detections with MEVA's own label boxes on the phase-1 tuning
clips, once a second. A labelled person or vehicle counts as found when a
detection of the same kind overlaps it by 30% or more, each used once. Only
"found" is reported: MEVA does not label everything in view, so an extra
detection is not necessarily wrong.

Usage (isolated, it reads downloaded labels)::

    .venv/bin/python -I scripts/size_check.py --dets runs/chip_dets --out runs/size_check.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.meva import is_vehicle, load_geometry, load_types  # noqa: E402
from scenelog.tracking import COCO_PERSON, Detections, _iou  # noqa: E402

DATA = ROOT.parent / "scenelog-data"
BINS = [0, 25, 40, 60, 90, 140, 10_000]  # height in the full 1080-line picture
MIN_IOU, FPS_LABEL, EVERY_S = 0.3, 30.0, 1.0
SAME_IOU = 0.7  # two labels of one kind overlapping this much are one person or vehicle


def one_clip(clip: str, dets_dir: str, min_score: float) -> dict:
    types = load_types(next(DATA.glob(f"meva-labels/**/{clip}.types.yml")))
    geom = load_geometry(next(DATA.glob(f"meva-geom-dev/**/{clip}.geom.yml")))
    truth: dict[int, list] = {}
    for oid, boxes in geom.items():
        t = types.get(oid, "").lower()
        kind = "vehicle" if is_vehicle(t) else "person" if t == "person" else None
        if kind:
            for f, b in boxes.items():
                truth.setdefault(f, []).append((kind, b))
    d = Detections.load(Path(dets_dir) / f"{clip}.npz")
    rows = d.rows[d.rows[:, 2] >= min_score]
    out: dict[str, list] = {}
    for k in range(int(d.frame_times[-1] / EVERY_S) + 1):
        t = k * EVERY_S
        here = rows[np.abs(rows[:, 0] - t) < 0.01]
        labels: list = []
        for kind, b in truth.get(round(t * FPS_LABEL), []):  # the same thing is often labelled once per activity
            if not any(k == kind and _iou(np.array(b), np.array([o]))[0] >= SAME_IOU for k, o in labels):
                labels.append((kind, b))
        cands = []
        for i, (kind, b) in enumerate(labels):
            same = np.flatnonzero(np.isin(here[:, 1], list(COCO_PERSON)) == (kind == "person"))
            if len(same):
                cands += [(-v, i, int(j)) for v, j in zip(_iou(np.array(b), here[same, 3:7]), same, strict=True)
                          if v >= MIN_IOU]
        hit, used = set(), set()
        for _, i, j in sorted(cands):
            if i not in hit and j not in used:
                hit.add(i)
                used.add(j)
        for i, (kind, b) in enumerate(labels):
            size = int(np.searchsorted(BINS, b[3] - b[1], side="right")) - 1
            row = out.setdefault(f"{kind}|{size}", [0, 0])
            row[0] += i in hit
            row[1] += 1
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dets", required=True)
    ap.add_argument("--min-score", type=float, default=0.1, help="the tracker uses detections from 0.1 up")
    ap.add_argument("--cameras", nargs="*")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    t0 = time.perf_counter()
    clips = [e["clip"] for e in json.loads((ROOT / "selection/clips.json").read_text())["dev"]
             if not args.cameras or e["camera"] in args.cameras]
    n = len(clips)
    with ProcessPoolExecutor(4) as pool:
        parts = list(pool.map(one_clip, clips, [args.dets] * n, [args.min_score] * n))
    total: dict[str, list] = {}
    for p in parts:
        for k, (a, b) in p.items():
            row = total.setdefault(k, [0, 0])
            row[0] += a
            row[1] += b
    table = []
    for kind in ("person", "vehicle"):
        for size in range(len(BINS) - 1):
            a, b = total.get(f"{kind}|{size}", (0, 0))
            if b:
                hi = f"{BINS[size + 1]}" if BINS[size + 1] < 10_000 else "up"
                table.append({"kind": kind, "height_px": f"{BINS[size]}-{hi}", "found": a, "labelled": b,
                              "share": round(a / b, 3)})
                print(f"{kind:8} {table[-1]['height_px']:>8} px: {a:5} of {b:5} found ({a / b:.0%})")
    Path(args.out).write_text(json.dumps({"dets": args.dets, "clips": clips, "min_score": args.min_score,
                                          "table": table}, indent=1) + "\n")
    print(f"{time.perf_counter() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
