"""Run the vehicle gate log on a set of clips.

For each clip: detect (or reuse saved detections), track with VisionTrack
using the gate-log tracker settings, find gate crossings, and write
``gate_log.json`` and a spreadsheet-ready ``gate_log.csv``.

Detection is the slow part (about real time); it stops starting new clips
after ``--budget-min`` minutes, and a re-run picks up where it stopped.

Usage (isolated, it reads downloaded video)::

    .venv/bin/python -I scripts/gate_side.py tune --videos DIR [DIR ...] \
        --detector yolox_s.onnx --dets runs/gate_dets --out runs/gate_tune
    .venv/bin/python -I scripts/gate_side.py test ...   # the four frozen test clips
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.gate import Gate, GateConfig, gate_log  # noqa: E402
from scenelog.meva import Clip  # noqa: E402
from scenelog.tracking import Detections, detect_clip, track_detections  # noqa: E402
from scenelog.view import off_view_spans, view_scores  # noqa: E402

VIEW_THRESHOLD = 0.3  # home-view match below this = camera looking elsewhere (docs/GATE_TUNING.md)

TEST_CLIPS = [  # fixed in planning/GATE_LOG.md before any counting
    "2018-03-07.11-00-07.11-05-07.school.G339",
    "2018-03-11.16-10-01.16-15-01.school.G339",
    "2018-03-15.15-10-00.15-15-00.school.G336",
    "2018-03-15.15-05-00.15-10-00.school.G336",
]


def gate_tracker_config():
    """ByteTracker settings for the gate log, fixed on the tuning clips.

    The default motion gate refuses a new track's second sighting when a
    vehicle moves far between frames (a car passing close to the camera moves
    over 100 pixels per frame at 5 frames per second), so passing cars were
    never tracked. The gate log turns that gate off.
    """
    from visiontrack import TrackerConfig

    return TrackerConfig(use_mahalanobis_gating=False)


def clips_for(role: str, gates: dict) -> list[str]:
    if role == "test":
        return TEST_CLIPS
    if role == "fresh":
        return [e["clip"] for e in json.loads((ROOT / "selection/gate_fresh_test.json").read_text())["clips"]]
    if role == "stay":  # time-stayed step: both G336 stretches, tuning stretch first
        blocks = json.loads((ROOT / "selection/stay_blocks.json").read_text())
        return [e["clip"] for b in ("tune", "test") for e in blocks[b]["clips"]]
    sel = json.loads((ROOT / "selection/clips.json").read_text())
    return [e["clip"] for side in ("dev", "test") for e in sel[side]
            if gates.get(e["camera"], {}).get("role") == "tune"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("role", choices=["tune", "test", "fresh", "stay"])
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--detector", required=True)
    ap.add_argument("--dets", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--budget-min", type=float, default=35.0)
    ap.add_argument("--fps", type=float, default=5.0)
    ap.add_argument("--pause-when-moved", action=argparse.BooleanOptionalAction, default=True)
    args = ap.parse_args()
    gates = {k: v for k, v in json.loads((ROOT / "selection/gates.json").read_text()).items()
             if not k.startswith("_")}
    cfg = GateConfig()
    Path(args.dets).mkdir(parents=True, exist_ok=True)
    start, left = time.perf_counter(), 0
    for clip in clips_for(args.role, gates):
        cam = clip.rsplit(".", 1)[1]
        det_file = Path(args.dets) / f"{clip}.npz"
        info_s = {}
        if det_file.exists():
            dets = Detections.load(det_file)
        else:
            if time.perf_counter() - start > args.budget_min * 60:
                left += 1
                continue
            video = next(p for d in args.videos for p in Path(d).glob(f"{clip}*.avi"))
            dets, info, secs = detect_clip(str(video), args.detector, args.fps)
            dets.save(det_file)
            info_s = {"detect_seconds": round(secs, 1), "video_seconds": round(info.duration_s, 1)}
        view_file = Path(args.dets) / f"{clip}.view.npz"
        if view_file.exists():
            z = np.load(view_file)
            vt, vs = z["times"], z["scores"]
        else:
            video = next(p for d in args.videos for p in Path(d).glob(f"{clip}*.avi"))
            ref = np.load(ROOT / "selection/gate_views" / f"{cam}.npy").astype(np.float32)
            vt, vs = view_scores(str(video), ref)
            np.savez_compressed(view_file, times=vt, scores=vs)
        paused = off_view_spans(vt, vs, VIEW_THRESHOLD) if args.pause_when_moved else []
        tracks = track_detections(dets, gate_tracker_config())
        log = gate_log(tracks, Gate.from_json(cam, gates[cam]), cfg, paused)
        watched = float(np.mean(vs >= VIEW_THRESHOLD)) if len(vs) else 1.0
        t_start = Clip.parse(clip).start_time
        rows = []
        for c in log:
            clock = (t_start + dt.timedelta(seconds=c.time_s)).strftime("%H:%M:%S") if t_start else ""
            rows.append({"clip": clip, "camera": cam, "time_s": round(c.time_s, 2), "clock": clock,
                         "direction": c.direction, "track_ids": list(c.track_ids),
                         "box": [round(v, 1) for v in c.box]})
        out = Path(args.out) / clip
        out.mkdir(parents=True, exist_ok=True)
        (out / "gate_log.json").write_text(json.dumps(
            {"clip": clip, "camera": cam, "config": asdict(cfg), **info_s,
             "pause_when_moved": args.pause_when_moved, "paused": [[round(a, 1), round(b, 1)] for a, b in paused],
             "share_on_home_view": round(watched, 3), "crossings": rows}, indent=1) + "\n")
        with open(out / "gate_log.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["date", "time", "direction", "camera", "seconds_into_clip"])
            for r in rows:
                w.writerow([clip[:10], r["clock"], r["direction"].capitalize(), cam, r["time_s"]])
            for a, b in paused:
                w.writerow([clip[:10], "", "Not watched (camera moved)", cam, f"{max(0.0, a):.1f}-{b:.1f}"])
        print(json.dumps({"clip": clip, "crossings": len(rows), "on_home_view": round(watched, 3), **info_s}), flush=True)
    print(f"done in {(time.perf_counter() - start) / 60:.1f} min; {left} clips left for the next run", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
