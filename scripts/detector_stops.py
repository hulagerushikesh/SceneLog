"""Which detector is best for stops and departures? (planning/DETECTOR_FOR_STOPS.md)

  detector_stops.py detect   the newer detector on the practice clips it has not read; stops after 30 minutes, run again
  detector_stops.py score    today's detector, the newer one, and both together, on the same clips
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import arrival_test as stops  # noqa: E402
import new_detector as newer  # noqa: E402
from scenelog.tracking import COCO_VEHICLE, Detections, _iou, frames, probe  # noqa: E402

READ, OUT = ROOT / "runs/newdet", ROOT / "runs/detector_stops"  # READ also holds the clips read on 25 December
SETTLED = json.loads((READ / "settings.json").read_text())
SAME = 0.5  # two boxes that overlap this much are one vehicle
WORK_MIN = 30


def detect() -> None:
    detector, began = newer.NewDetector(SETTLED["evened"], READ / "cache"), time.time()
    for clip in [p.stem for part in stops.practice_clips() for p in part]:
        out = READ / f"{clip}.npz"
        if out.exists():
            continue
        if time.time() - began > WORK_MIN * 60:
            print("rest now, then run again")
            return
        video, t0 = str(next(stops.DATA.glob(f"meva-video-*/{clip}*.avi"))), time.time()
        info = probe(video)
        size, rows, times = np.array([info.width, info.height] * 2), [], []
        for n, picture in enumerate(frames(video, newer.FPS, (newer.SIDE, newer.SIDE))):
            times.append(n / newer.FPS)
            rows += [[times[-1], c, s, *(np.array(b) * size)] for c, s, *b in detector.detect(picture)]
        Detections(np.array(rows, float).reshape(-1, 7), np.array(times)).save(out)
        print(clip, f"{len(times)} pictures in {time.time() - t0:.0f} s", flush=True)
    print("all read")


def vehicles(d: Detections) -> np.ndarray:
    return d.rows[np.isin(d.rows[:, 1], list(COCO_VEHICLE))]


def together(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """One box for each vehicle, the surer one where both detectors saw it."""
    rows = np.vstack([a, b])
    kept = []
    for t in np.unique(rows[:, 0]):
        now = rows[rows[:, 0] == t]
        now = now[np.argsort(-now[:, 2], kind="stable")]
        mine: list[np.ndarray] = []
        for r in now:
            if not mine or _iou(r[3:7], np.array([m[3:7] for m in mine])).max() < SAME:
                mine.append(r)
        kept += mine
    return np.array(kept).reshape(-1, 7)


def prepare(today: Path) -> None:
    """The newer detector's boxes on today's scale, alone and together with today's."""
    old, new = Detections.load(today), Detections.load(READ / today.name)
    old.rows[:, 0], new.rows[:, 0] = np.round(old.rows[:, 0], 6), np.round(new.rows[:, 0], 6)
    times = np.round(old.frame_times if len(old.frame_times) <= len(new.frame_times) else new.frame_times, 6)
    a, b = vehicles(old), vehicles(new)
    b[:, 2] = np.minimum(1, b[:, 2] * newer.SURE / SETTLED["cut_off"])
    b = b[b[:, 2] >= 0.1]  # today's detector keeps nothing below this either
    a, b = a[a[:, 0] <= times[-1]], b[b[:, 0] <= times[-1]]
    for name, rows in (("today", a), ("newer", b), ("both", together(a, b))):
        (OUT / name).mkdir(parents=True, exist_ok=True)
        Detections(rows, times).save(OUT / name / today.name)


def score() -> None:
    two, other = stops.practice_clips()
    out: dict = {}
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(prepare, two + other))
        jobs = {}
        for name in ("today", "newer", "both"):
            for way, logged in (("diary", stops.by_the_diary), ("rule", stops.by_the_rule)):
                jobs[name, way, "main"] = [pool.submit(stops.judge, p.stem, OUT / name / p.name, logged) for p in two]
                jobs[name, way, "other"] = [pool.submit(stops.judge, p.stem, OUT / name / p.name, logged, stops.WHOLE) for p in other]
        for key, parts in jobs.items():
            rows = [r.result() for r in parts]
            out[" ".join(key)] = stops.total(rows) | {"clips": rows}
            print(*key, stops.total(rows), flush=True)
    (OUT / "score.json").write_text(json.dumps(out) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("detect", "score"):
        sys.exit(__doc__)
    {"detect": detect, "score": score}[sys.argv[1]]()
