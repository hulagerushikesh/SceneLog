"""How often is a person's head blurred in the app's pictures and clips? (planning/TWO_WEEK_PLAN.md, D8)

Uses MEVA's own label boxes on the phase-1 tuning clips, every 2 seconds. A
labelled person counts as blurred when 70% or more of their head (the top
fifth of their box, middle half) lies under the blur. Two ways are compared:
blurring people who are followed, and blurring every single sighting, however
unsure, close to that moment. With ``--videos``, a third way on fewer moments:
also searching the picture itself, enlarged, as the app does.

Usage (isolated, it reads downloaded labels and video)::

    .venv/bin/python -I scripts/blur_check.py --dets runs/chip_dets --out runs/blur_check.json [--videos DIR]
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from closer_look import DETECTOR, labels, video_of  # noqa: E402
from scenelog.privacy import head_region  # noqa: E402
from scenelog.redact import boxes_from_detector, boxes_from_sightings, boxes_from_tracks  # noqa: E402
from scenelog.tracking import Detections, gate_tracker_config, make_detector, track_detections  # noqa: E402

BINS = [0, 40, 60, 90, 140, 10_000]
SIZE, COVER, EVERY_S = (1920, 1080), 0.7, 2


def head(b) -> tuple[int, int, int, int]:
    w, h = b[2] - b[0], b[3] - b[1]
    return int(max(0, b[0] + w / 4)), int(max(0, b[1])), int(min(SIZE[0], b[2] - w / 4)) + 1, int(min(SIZE[1], b[1] + h / 5)) + 1


def share_blurred(b, boxes) -> float:
    x1, y1, x2, y2 = head(b)
    m = np.zeros((max(1, y2 - y1), max(1, x2 - x1)), bool)
    for r in (head_region(p, SIZE) for p in boxes):
        m[max(0, r[1] - y1):max(0, r[3] - y1), max(0, r[0] - x1):max(0, r[2] - x1)] = True
    return float(m.mean())


def one_clip(clip: str, dets: str) -> dict:
    d = Detections.load(Path(dets) / f"{clip}.npz")
    tracks = track_detections(d, gate_tracker_config())
    out: dict[str, list] = {}
    for s, people in labels(clip).items():
        if s % EVERY_S or s > d.frame_times[-1]:
            continue
        followed = boxes_from_tracks(tracks, s)
        seen = followed + boxes_from_sightings(d, s)
        for _, b in people:
            size = int(np.searchsorted(BINS, b[3] - b[1], side="right")) - 1
            row = out.setdefault(str(size), [0, 0, 0])
            row[0] += share_blurred(b, followed) >= COVER
            row[1] += share_blurred(b, seen) >= COVER
            row[2] += 1
    return out


def fresh_look(clips: list[str], dets: str, videos: list[str], per_clip: int = 30) -> list[dict]:
    detector, counts = make_detector(str(DETECTOR)), {}
    for clip in clips:
        d, truth = Detections.load(Path(dets) / f"{clip}.npz"), labels(clip)
        seconds = [s for s in sorted(truth) if s <= d.frame_times[-1]]
        if not seconds:
            continue
        cap = cv2.VideoCapture(str(video_of(clip, videos)))
        for s in seconds[::max(1, len(seconds) // per_clip)][:per_clip]:
            cap.set(cv2.CAP_PROP_POS_MSEC, s * 1000.0)
            ok, frame = cap.read()
            if not ok:
                continue
            near = boxes_from_sightings(d, s)
            both = near + boxes_from_detector(detector, cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            for _, b in truth[s]:
                row = counts.setdefault(int(np.searchsorted(BINS, b[3] - b[1], side="right")) - 1, [0, 0, 0])
                row[0] += share_blurred(b, near) >= COVER
                row[1] += share_blurred(b, both) >= COVER
                row[2] += 1
        cap.release()
    out = []
    for i, (a, b, n) in sorted(counts.items()):
        out.append({"height_px": f"{BINS[i]}-{BINS[i + 1] if BINS[i + 1] < 10_000 else 'up'}", "every_sighting": a, "and_fresh_look": b, "people": n})
        print(f"{out[-1]['height_px']:>8} px: every sighting {a}/{n} ({a / n:.0%}), and a fresh look {b}/{n} ({b / n:.0%})")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--videos", nargs="*")
    ap.add_argument("--dets", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    clips = [e["clip"] for e in json.loads((ROOT / "selection/clips.json").read_text())["dev"]]
    with ProcessPoolExecutor(3) as pool:
        parts = list(pool.map(one_clip, clips, [args.dets] * len(clips)))
    table = []
    for i in range(len(BINS) - 1):
        a, b, n = np.sum([p.get(str(i), [0, 0, 0]) for p in parts], axis=0).tolist()
        if n:
            table.append({"height_px": f"{BINS[i]}-{BINS[i + 1] if BINS[i + 1] < 10_000 else 'up'}", "followed": a, "every_sighting": b, "people": n})
            print(f"{table[-1]['height_px']:>8} px: followed {a}/{n} ({a / n:.0%}), every sighting {b}/{n} ({b / n:.0%})")
    fresh = fresh_look(clips, args.dets, args.videos) if args.videos else None
    Path(args.out).write_text(json.dumps({"dets": args.dets, "cover": COVER, "table": table, "fresh": fresh}, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
