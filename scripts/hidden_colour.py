"""The colour of vehicles half hidden behind another one (planning/HIDDEN_COLOUR.md).

  hidden_colour.py draw    which vehicles, and pictures to name them by eye
  hidden_colour.py score   the colours said for them, and again for the vehicles of the two past colour tests
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import vehicle_names as names  # noqa: E402
from scenelog.looks import SURE, best_moments, clearness, follow, look  # noqa: E402
from scenelog.tracking import COCO_VEHICLE, Detections, _iou, gate_tracker_config, track_detections  # noqa: E402

OUT, ANSWERS = ROOT / "runs/hidden_colour", ROOT / "selection/hidden_colour_names.json"
COVERED = 0.3
PAINT = (0.14, 0.38, 0.86, 0.72)  # where the paint is looked for in a box (scenelog.looks)


def covered(box, others: np.ndarray) -> float:
    """The share of the paint that lies behind vehicles standing nearer to the camera."""
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    grid = np.zeros((40, 40), bool)
    xs = x1 + w * np.linspace(PAINT[0], PAINT[2], 40)
    ys = y1 + h * np.linspace(PAINT[1], PAINT[3], 40)
    for o in others:
        if o[3] > y2 and _iou(np.array(box), o[None])[0] < 0.6:
            grid |= ((ys >= o[1]) & (ys <= o[3]))[:, None] & ((xs >= o[0]) & (xs <= o[2]))
    return float(grid.mean())


def of_clip(dets: Path) -> list[dict]:
    clip = dets.stem
    video = next((v for v in names.DATA.glob(f"meva-video-*/{clip}*.avi")), None)
    if video is None:
        return []
    d, out, there = Detections.load(dets), [], []
    d.rows = d.rows[np.isin(d.rows[:, 1], list(COCO_VEHICLE))]
    for t in track_detections(d, gate_tracker_config()):
        if t.end - t.start < names.LONG_S or np.median(t.boxes[:, 3] - t.boxes[:, 1]) < names.HIGH:
            continue
        i = len(t.times) // 2
        at, box = float(t.times[i]), [round(float(v), 1) for v in t.boxes[i]]
        path = follow(d, at, box)
        if not path:
            continue
        best = best_moments(path, clearness(path, d, names.SIZE), 5)
        share = np.median([covered(s.box, d.rows[(np.abs(d.rows[:, 0] - s.t) < 0.01) & (d.rows[:, 2] >= 0.3), 3:7]) for s in best])
        if share < COVERED or (there and _iou(np.array(box), np.array(there)).max() > 0.4):
            continue
        there.append(box)
        out.append({"camera": clip.split(".")[-1], "day": clip[:10], "video": str(video), "dets": str(dets), "t": at, "box": box, "covered": round(float(share), 2)})
    return out


def draw() -> None:
    import cv2

    OUT.mkdir(parents=True, exist_ok=True)
    files = {p.stem: p for d in ("colour_test", "detector_stops/newer") for p in sorted((ROOT / "runs" / d).glob("*.npz"))}
    with ProcessPoolExecutor(4) as pool:
        found = [v for r in pool.map(of_clip, [files[k] for k in sorted(files)]) for v in r]
    by_camera: dict[str, list] = {}
    for v in found:  # one that stands still is taken once for each camera and day
        mine = by_camera.setdefault(v["camera"], [])
        if not any(o["day"] == v["day"] and _iou(np.array(v["box"]), np.array([o["box"]]))[0] > 0.4 for o in mine):
            mine.append(v)
    picked = [v for _, mine in sorted(by_camera.items()) for v in mine]
    print({cam: len(mine) for cam, mine in sorted(by_camera.items())})
    (OUT / "drawn.json").write_text(json.dumps(picked, indent=1))
    with ProcessPoolExecutor(3) as pool:
        tiles = list(pool.map(names.picture, range(len(picked)), picked))
    for k in range(0, len(tiles), 20):
        page = tiles[k:k + 20] + [np.full_like(tiles[0], 255)] * (20 - len(tiles[k:k + 20]))
        cv2.imwrite(str(OUT / f"page{k // 20}.jpg"), np.vstack([np.hstack(page[r * 5:r * 5 + 5]) for r in range(4)]))


def said(p: dict) -> dict:
    import cv2

    cv2.setNumThreads(1)
    return look(cv2.VideoCapture(p["video"]), Detections.load(p["dets"]), p["t"], p["box"])


def score() -> None:
    sets = {"half hidden": (OUT / "drawn.json", ANSWERS),
            "first test": (ROOT / "runs/vehicle_names/drawn.json", ROOT / "selection/vehicle_names.json"),
            "second test": (ROOT / "runs/colour_test/drawn.json", ROOT / "selection/colour_test_names.json")}
    out = {}
    with ProcessPoolExecutor(4) as pool:
        for name, (drawn, answers) in sets.items():
            truth = json.loads(answers.read_text())
            named = list(pool.map(said, json.loads(drawn.read_text()), chunksize=4))
            rows = [(i, a["colour"], n.get("colour"), (n.get("numbers") or {}).get("sure", 0)) for i, (a, n) in enumerate(zip(truth, named, strict=True)) if a["colour"]]
            sure = [r for r in rows if r[3] >= SURE]
            print(f"{name}: right {sum(r[2] in r[1] for r in rows)} of {len(rows)}; written in the diary {len(sure)}, "
                  f"right {sum(r[2] in r[1] for r in sure)}; wrong: {[(r[0], r[1], r[2], r[3]) for r in sure if r[2] not in r[1]]}")
            out[name] = rows
    (OUT / "score.json").write_text(json.dumps(out) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("draw", "score"):
        sys.exit(__doc__)
    {"draw": draw, "score": score}[sys.argv[1]]()
