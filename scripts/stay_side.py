"""Time stayed: match gate-log Ins with Outs over an unbroken stretch of clips.

Reads the gate logs of one block in selection/stay_blocks.json (run the gate
log first with ``gate_side.py stay``), re-tracks each clip from its saved
detections to get the vehicle boxes around each crossing, takes a few
pictures of the vehicle from the video, and matches Ins with Outs
(``scenelog.stay``). Writes ``stays.json`` and a spreadsheet-ready
``stays.csv``.

Usage (isolated, it reads downloaded video)::

    .venv/bin/python -I scripts/stay_side.py tune --logs runs/gate_stay --dets runs/gate_dets \
        --videos DIR [DIR ...] --out runs/stay_tune
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from gate_side import gate_tracker_config  # noqa: E402
from scenelog.meva import Clip  # noqa: E402
from scenelog.stay import StayConfig, crop_hist, crop_shape, mean_look, pair_stays, plan_crops  # noqa: E402
from scenelog.tracking import Detections, track_detections  # noqa: E402


def clip_looks(clip: str, crossings: list[dict], dets_dir: Path, video: Path, cfg: StayConfig):
    """One Look per crossing (None when no picture could be taken)."""
    tracks = {t.track_id: t for t in track_detections(Detections.load(dets_dir / f"{clip}.npz"),
                                                       gate_tracker_config())}
    cap = cv2.VideoCapture(str(video))
    looks = []
    for c in crossings:
        trs = [tracks[i] for i in c["track_ids"] if i in tracks]
        if not trs:
            looks.append(None)
            continue
        times = np.concatenate([t.times for t in trs])
        boxes = np.concatenate([t.boxes for t in trs])
        plan = plan_crops(times, boxes, c["time_s"], c["box"], cfg)
        hists, shapes = [], []
        for t, box in plan.samples:
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
            ok, frame = cap.read()
            if ok:
                hists.append(crop_hist(frame, box, cfg.shrink))
                shapes.append(crop_shape(frame, box))
        looks.append(mean_look(hists, plan.height, shapes))
    cap.release()
    return looks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("block", choices=["tune", "test"])
    ap.add_argument("--logs", required=True)
    ap.add_argument("--dets", required=True)
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", help="JSON of StayConfig values to override (tuning only)")
    args = ap.parse_args()
    block = json.loads((ROOT / "selection/stay_blocks.json").read_text())[args.block]
    cfg = StayConfig()
    if args.config:
        cfg = replace(cfg, **json.loads(args.config))
    t0 = time.perf_counter()
    entries, looks = [], []
    base = Clip.parse(block["clips"][0]["clip"]).start_time
    for e in block["clips"]:
        clip = e["clip"]
        log = json.loads((Path(args.logs) / clip / "gate_log.json").read_text())
        video = next(p for d in args.videos for p in Path(d).glob(f"{clip}*.avi"))
        offset = (Clip.parse(clip).start_time - base).total_seconds()
        looks += clip_looks(clip, log["crossings"], Path(args.dets), video, cfg)
        for c in log["crossings"]:
            entries.append({**c, "block_s": round(offset + c["time_s"], 2)})
    stays = pair_stays([e["block_s"] for e in entries], [e["direction"] for e in entries], looks, cfg)

    def clock(s):
        return (base + dt.timedelta(seconds=s)).strftime("%H:%M:%S") if s is not None else None

    rows = [{"in_entry": s.in_idx, "out_entry": s.out_idx, "arrived": clock(s.in_time), "left": clock(s.out_time),
             "arrived_block_s": s.in_time, "left_block_s": s.out_time,
             "stayed_s": round(s.stayed_s, 1) if s.stayed_s is not None else None,
             "cost": round(s.cost, 3) if s.cost is not None else None} for s in stays]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "stays.json").write_text(json.dumps(
        {"block": args.block, "camera": block["camera"], "config": asdict(cfg),
         "seconds": round(time.perf_counter() - t0, 1), "entries": entries,
         "no_picture": [i for i, lk in enumerate(looks) if lk is None], "stays": rows}, indent=1) + "\n")
    with open(out / "stays.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["arrived", "left", "stayed"])
        for r in rows:
            stayed = f"{int(r['stayed_s'] // 60)} min {int(r['stayed_s'] % 60)} s" if r["stayed_s"] is not None else ""
            w.writerow([r["arrived"] or "already inside when the video starts",
                        r["left"] or "still inside when the video ends", stayed])
    n_pairs = sum(r["stayed_s"] is not None for r in rows)
    print(json.dumps({"block": args.block, "entries": len(entries), "matched": n_pairs,
                      "seconds": round(time.perf_counter() - t0, 1)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
