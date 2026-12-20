"""Run detection, tracking and the track rules (no language model) on one side.

Tracks are saved per clip (``tracks.npz``), so the rules can be re-run in
seconds without detecting again. Clips that already have tracks are not
re-detected. New detection stops once the time budget is used, so one run
stays inside the laptop's 40-minute limit; run it again after a rest.

Usage (isolated, it reads downloaded video)::

    .venv/bin/python -I scripts/run_side.py dev --videos DIR --detector MODEL.onnx \
        --out runs/dev_rules [--budget-min 35]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.events import propose  # noqa: E402
from scenelog.pipeline import to_events, write_outputs  # noqa: E402
from scenelog.tracking import TrackingResult, track_clip  # noqa: E402

# A 5-minute clip takes about 4 minutes; don't start one with less than this left.
MIN_LEFT_S = 5 * 60


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("side", choices=["dev", "test"])
    ap.add_argument("--videos", required=True)
    ap.add_argument("--detector", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=float, default=5.0)
    ap.add_argument("--budget-min", type=float, default=35.0)
    args = ap.parse_args()

    sel = json.loads((ROOT / "selection/clips.json").read_text())
    start = time.perf_counter()
    budget = args.budget_min * 60
    tracked = left = 0
    for entry in sel[args.side]:
        clip = entry["clip"]
        out = Path(args.out) / clip
        tracks_path = out / "tracks.npz"
        video = next(Path(args.videos).glob(f"{clip}*.avi"))
        if tracks_path.exists():
            result = TrackingResult.load(tracks_path)
        elif budget - (time.perf_counter() - start) < MIN_LEFT_S:
            left += 1
            continue
        else:
            result = track_clip(str(video), args.detector, sample_fps=args.fps)
            out.mkdir(parents=True, exist_ok=True)
            result.save(tracks_path)
            tracked += 1
        length = result.frames / args.fps
        cands = propose(result.tracks, (result.info.width, result.info.height), length)
        events = to_events(str(video), cands)
        summary = {
            "clip": clip, "detector": Path(args.detector).name, "sample_fps": args.fps,
            "video_seconds": round(length, 1),
            "tracking_seconds": round(result.seconds, 1),
            "tracks": len(result.tracks),
            "person_tracks": sum(t.kind == "person" for t in result.tracks),
            "vehicle_tracks": sum(t.kind == "vehicle" for t in result.tracks),
            "candidates": len(events),
            "width": result.info.width, "height": result.info.height, "video_fps": result.info.fps,
        }
        write_outputs(out, events, summary)
        print(json.dumps(summary), flush=True)
    print(f"tracked {tracked} new clips in {(time.perf_counter() - start) / 60:.1f} min; "
          f"{left} left for the next run", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
