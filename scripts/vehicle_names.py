"""The test of planning/VEHICLE_NAMES.md: are a vehicle's kind and colour right on cameras never used for them?

Usage (isolated, it reads downloaded video)::

    python -I scripts/vehicle_names.py draw     # which vehicles, and pictures to name them by eye
    python -I scripts/vehicle_names.py run      # once, after the answers are written down

The second test, of the colour rule, on five other cameras (planning/COLOUR_TEST.md)::

    python -I scripts/vehicle_names.py --second detect   # today's detector on its clips; run again after a rest
    python -I scripts/vehicle_names.py --second draw
    python -I scripts/vehicle_names.py --second run
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from scenelog.looks import CloserLook, best_moments, clearness, enlarge, follow, look  # noqa: E402
from scenelog.tracking import Detections, _iou, gate_tracker_config, track_detections  # noqa: E402

CAMERAS, SEED, EACH, HIGH, LONG_S = ("G328", "G339", "G340", "G436"), 20261228, 25, 60, 2.0
DATA, OUT = ROOT.parent / "scenelog-data", ROOT / "runs/vehicle_names"
MODEL = DATA / "models/detector/rfdetr_small.onnx"
SIZE = (1920, 1080)
ANSWERS = ROOT / "selection/vehicle_names.json"
SECOND = [c | {"folder": folder} for name, folder in (("colour_test", "meva-video-colour"), ("colour_test_more", "meva-video-colour-more"))
          for c in json.loads((ROOT / f"selection/{name}.json").read_text())["test"]["clips"]]
LEAST = 60  # fewer vehicles than this in the second test: not enough evidence


def use_second() -> None:
    global CAMERAS, SEED, OUT, ANSWERS
    CAMERAS, SEED = tuple(sorted({c["camera"] for c in SECOND})), 20261229
    OUT, ANSWERS = ROOT / "runs/colour_test", ROOT / "selection/colour_test_names.json"


def detect(_) -> int:
    from scenelog.tracking import detect_clip

    OUT.mkdir(parents=True, exist_ok=True)
    began = time.time()
    for c in SECOND:
        out = OUT / f"{c['clip']}.npz"
        if out.exists():
            continue
        if time.time() - began > 35 * 60:
            print("rest now, then run again")
            return 0
        video = DATA / c["folder"] / Path(c["video_key"]).name
        dets, info, secs = detect_clip(str(video), str(DATA / "models/detector/yolox_s.onnx"), 5.0)
        dets.save(out)
        print(c["clip"], f"{info.width}x{info.height}", f"{secs / 60:.1f} min", flush=True)
    return 0


def clips() -> list[tuple[str, str, str, str]]:
    """(camera, day, video, saved detections) of every clip of the test cameras on the laptop."""
    out = []
    for v in sorted(DATA.glob("meva-video-*/*.avi")):
        name = v.name.split(".r13")[0]
        saved = [p for d in ("chip_dets", "arrival_test", "alert_learning", "colour_test") if (p := ROOT / "runs" / d / f"{name}.npz").exists()]
        if name.split(".")[-1] in CAMERAS and saved:
            out.append((name.split(".")[-1], name[:10], str(v), str(saved[0])))
    return out


def draw(_) -> int:
    pool: dict[str, list] = {c: [] for c in CAMERAS}
    parked: dict[tuple, list] = {}
    for cam, day, video, dets in clips():
        d = Detections.load(dets)
        for t in track_detections(d, gate_tracker_config()):
            b = np.median(t.boxes, axis=0)
            if t.kind != "vehicle" or t.end - t.start < LONG_S or np.median(t.boxes[:, 3] - t.boxes[:, 1]) < HIGH:
                continue
            c = (t.boxes[:, :2] + t.boxes[:, 2:]) / 2
            if np.linalg.norm(np.ptp(c, axis=0)) < 0.5 * (b[2] - b[0]):  # stood still all along
                there = parked.setdefault((cam, day), [])
                if there and _iou(b, np.array(there)).max() > 0.4:
                    continue
                there.append(b)
            i = len(t.times) // 2
            pool[cam].append({"camera": cam, "video": video, "dets": dets, "t": float(t.times[i]),
                              "box": [round(float(v), 1) for v in t.boxes[i]]})
    rng, picked = np.random.default_rng(SEED), []
    for cam in CAMERAS:
        n = len(pool[cam])
        picked += [pool[cam][i] for i in sorted(rng.choice(n, min(n, EACH), replace=False))]
        print(cam, "vehicles", n, "drawn", min(n, EACH))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "drawn.json").write_text(json.dumps(picked, indent=1))
    import cv2

    tiles = []
    with ProcessPoolExecutor(3) as pool_:
        tiles = list(pool_.map(picture, range(len(picked)), picked))
    for k in range(0, len(tiles), 20):
        page = tiles[k:k + 20] + [np.full_like(tiles[0], 255)] * (20 - len(tiles[k:k + 20]))
        cv2.imwrite(str(OUT / f"page{k // 20}.jpg"), np.vstack([np.hstack(page[r * 5:r * 5 + 5]) for r in range(4)]))
    return 0


def picture(i: int, p: dict) -> np.ndarray:
    """The vehicle at its two clearest moments, with its number and no name."""
    import cv2

    cap, d = cv2.VideoCapture(p["video"]), Detections.load(p["dets"])
    path, side = follow(d, p["t"], p["box"]), []
    for s in best_moments(path, clearness(path, d, SIZE), 2, 1.5):
        cap.set(cv2.CAP_PROP_POS_MSEC, s.t * 1000.0)
        ok, frame = cap.read()
        if ok:
            c = enlarge(frame, s.box)
            cv2.rectangle(c.picture, *[tuple(int(v) for v in q) for q in (c.box[:2], c.box[2:])], (0, 255, 255), 2)
            side.append(cv2.resize(c.picture, (190, 190), interpolation=cv2.INTER_AREA))
    side += [np.full((190, 190, 3), 200, np.uint8)] * (2 - len(side))
    tile = np.hstack(side)
    cv2.putText(tile, str(i), (4, 26), 0, 0.9, (0, 0, 0), 5)
    cv2.putText(tile, str(i), (4, 26), 0, 0.9, (255, 255, 255), 2)
    return cv2.copyMakeBorder(tile, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=(255, 255, 255))


def name(p: dict) -> dict:
    import cv2

    cv2.setNumThreads(1)
    return look(cv2.VideoCapture(p["video"]), Detections.load(p["dets"]), p["t"], p["box"], CloserLook(MODEL))


def run(_) -> int:
    out = OUT / "named.json"
    if out.exists():
        print("already run once; the answer stands")
        return 1
    drawn = json.loads((OUT / "drawn.json").read_text())
    truth = json.loads(ANSWERS.read_text())
    if len(truth) != len(drawn):
        raise SystemExit("write down every answer first")
    if OUT.name == "colour_test" and sum(bool(a["kind"]) for a in truth) < LEAST:
        raise SystemExit("not enough vehicles: not run, no result")
    with ProcessPoolExecutor(2) as pool:
        named = list(pool.map(name, drawn, chunksize=5))
    out.write_text(json.dumps(named, indent=1))
    rows = [(i, p["camera"], a, n) for i, (p, a, n) in enumerate(zip(drawn, truth, named, strict=True)) if a["kind"]]
    print(f"{len(rows)} vehicles, {len(drawn) - len(rows)} could not be made out")
    for what, needed in (("kind", 0.9), ("colour", 0.8)):
        right = [n.get(what) in a[what] for _, _, a, n in rows]
        print(f"{what}: {sum(right)} of {len(rows)} right, {sum(right) / len(rows):.0%} (needed {needed:.0%})")
        for cam in CAMERAS:
            r = [ok for ok, x in zip(right, rows, strict=True) if x[1] == cam]
            print(f"  {cam}: {sum(r)} of {len(r)}")
        for ok, (i, cam, a, n) in zip(right, rows, strict=True):
            if not ok:
                print(f"  wrong: {i} {cam} is {' or '.join(a[what])}, said {n.get(what)}")
    sure = [n.get("colour") in a["colour"] for _, _, a, n in rows if n.get("numbers", {}).get("sure", 0) >= 0.5]
    print(f"colour, only when at least half sure: {sum(sure)} of {len(sure)}")
    other = [n.get("kind") in a["kind"] for _, _, a, n in rows if "car" not in a["kind"]]
    print(f"not cars: {sum(other)} of {len(other)} kinds right")
    return 0


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("step", choices=("detect", "draw", "run"))
    a.add_argument("--second", action="store_true", help="the second test, planning/COLOUR_TEST.md")
    args = a.parse_args()
    if args.second:
        use_second()
    elif args.step == "detect":
        a.error("the first test used detections already saved")
    raise SystemExit({"detect": detect, "draw": draw, "run": run}[args.step](args))
