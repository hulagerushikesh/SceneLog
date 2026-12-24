"""What should the extra speed buy? (planning/EXTRA_SPEED.md, R2)

``detect`` goes once over the busiest 2.5 minutes of each tuning clip at 10
pictures a second and saves every detection with where it came from: the whole
picture, the left or right half enlarged, or the enlarged square around the
drawn place. ``score`` puts the four ways together from those, follows people,
and compares each way with MEVA's own label boxes. ``sheet`` makes pictures of random extra tracks, to
look at by eye (kept on this laptop, never published).

Usage (isolated, it reads downloaded video and labels)::

    .venv/bin/python -I scripts/closer_look.py detect --videos DIR --out runs/closer
    .venv/bin/python -I scripts/closer_look.py score --out runs/closer
    .venv/bin/python -I scripts/closer_look.py sheet --videos DIR --out runs/closer --way place
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import resource
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.areas import Area  # noqa: E402
from scenelog.meva import load_geometry, load_types  # noqa: E402
from scenelog.tracking import (  # noqa: E402
    Detections,
    _iou,
    closer_square,
    detect_size,
    gate_tracker_config,
    looks,
    make_detector,
    merge_people,
    people_in,
    probe,
    track_detections,
)

DATA = ROOT.parent / "scenelog-data"
DETECTOR = DATA / "models/detector/yolox_s.onnx"
FPS, FPS_LABEL, SMALL_PX, MIN_IOU, SAME_IOU = 10, 30.0, 60, 0.3, 0.7
WINDOW_S = 150  # of each clip, the stretch with the most labelled people
WHOLE, LEFT, RIGHT, PLACE = range(4)
WAYS = {"today": (5, {WHOLE}), "halves": (5, {WHOLE, LEFT, RIGHT}), "place": (5, {WHOLE, PLACE}), "more": (10, {WHOLE})}
PLACES = {  # drawn on one still per camera before any run, on the ground, in full-picture pixels
    "G424": [[1230, 200], [1919, 200], [1919, 330], [1230, 330]],
    "G328": [[930, 630], [1500, 630], [1500, 830], [930, 830]],
    "G340": [[0, 75], [1000, 75], [1000, 260], [0, 260]],
}


def sections(camera: str, size: tuple[int, int]) -> dict[int, tuple[int, int, int, int]]:
    w, h = size
    return {LEFT: (0, 0, h, h), RIGHT: (w - h, 0, w, h), PLACE: closer_square(PLACES[camera], size)}


def clips() -> list[tuple[str, str]]:
    return [(e["clip"], e["camera"]) for e in json.loads((ROOT / "selection/clips.json").read_text())["dev"]]


def video_of(clip: str, dirs: list[str]) -> Path:
    return next(p for d in dirs for p in Path(d).glob(f"{clip}*.avi"))


def busiest(clip: str) -> int:
    """Start (in seconds) of the stretch with the most labelled people."""
    n = np.zeros(301 + WINDOW_S)
    for s, people in labels(clip).items():
        n[min(s, 300)] += len(people)
    sums = np.convolve(n, np.ones(WINDOW_S), "valid")[:300 - WINDOW_S + 1]
    return int(np.argmax(sums)) if sums.max() else -1


def detect(args) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    detector, t_all = make_detector(str(DETECTOR)), time.perf_counter()
    for clip, camera in clips():
        f = out / f"{clip}.npz"
        if f.exists() or (args.clips and clip not in args.clips):
            continue
        if time.perf_counter() - t_all > args.work_min * 60:
            print("time to rest; run again for the rest")
            break
        start = busiest(clip)
        if start < 0:
            print(json.dumps({"clip": clip, "skipped": "no labelled people"}), flush=True)
            continue
        video = video_of(clip, args.videos)
        info = probe(str(video))
        size, small = (info.width, info.height), detect_size(info, detector.input_size)
        scale = np.array([size[0] / small[0], size[1] / small[1]] * 2)
        parts, rows, times, spent, t0 = sections(camera, size), [], [], np.zeros(4), time.perf_counter()
        views = looks(str(video), FPS, small, list(parts.values()), detector.input_size, start, args.max_seconds)
        for n, (whole, squares) in enumerate(views):
            t = round(start + n / FPS, 1)
            times.append(t)
            t1 = time.perf_counter()
            rows += [[t, d.class_id, d.score, *(d.xyxy * scale), WHOLE] for d in detector.detect(whole)]
            spent[WHOLE] += time.perf_counter() - t1
            if n % 2 == 0:
                for (src, box), square in zip(parts.items(), squares, strict=True):
                    t1 = time.perf_counter()
                    rows += [[t, *r, src] for r in people_in(detector, square, box, size)]
                    spent[src] += time.perf_counter() - t1
        np.savez_compressed(f, rows=np.array(rows, float).reshape(-1, 8), frame_times=np.array(times), size=size)
        print(json.dumps({"clip": clip, "from_s": start, "seconds": round(time.perf_counter() - t0, 1), "video_s": len(times) / FPS,
                          "looking_s": dict(zip(("whole", "left", "right", "place"), spent.round(1).tolist(), strict=True)),
                          "memory_gb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2)}), flush=True)
    return 0


def way_detections(path: Path, way: str) -> Detections:
    z, (fps, sources) = np.load(path), WAYS[way]
    keep = np.round(z["frame_times"] * FPS).astype(int) % (FPS // fps) == 0
    rows = z["rows"][np.isin(z["rows"][:, 7], list(sources))]
    rows = rows[np.round(rows[:, 0] * FPS).astype(int) % (FPS // fps) == 0]
    if len(sources) > 1:  # one box per person where two looks saw them
        order = np.argsort(rows[:, 0], kind="stable")
        rows = rows[order]
        cuts = np.flatnonzero(np.diff(rows[:, 0])) + 1
        rows = np.vstack([merge_people(part) for part in np.split(rows, cuts)])
    return Detections(rows[:, :7], z["frame_times"][keep])


def follow(path: Path, way: str) -> list:
    cfg = gate_tracker_config()
    if WAYS[way][0] != 5:  # the tracker waits a number of pictures; keep the same seconds
        cfg = dataclasses.replace(cfg, max_age=cfg.max_age * WAYS[way][0] // 5)
    return [t for t in track_detections(way_detections(path, way), cfg) if t.kind == "person"]


def labels(clip: str) -> dict[int, list]:
    """Labelled people once a second: {second: [(id, box)]}, the same person labelled twice counted once."""
    types = load_types(next(DATA.glob(f"meva-labels/**/{clip}.types.yml")))
    geom = load_geometry(next(DATA.glob(f"meva-geom-dev/**/{clip}.geom.yml")))
    out: dict[int, list] = {}
    for oid, boxes in sorted(geom.items()):
        if types.get(oid, "").lower() != "person":
            continue
        for f, b in boxes.items():
            if f % FPS_LABEL == 0:
                here = out.setdefault(int(f // FPS_LABEL), [])
                if not here or _iou(np.array(b, float), np.array([o for _, o in here], float)).max() < SAME_IOU:
                    here.append((oid, b))
    return out


def at_second(tracks: list, s: int) -> list[tuple[int, np.ndarray]]:
    out = []
    for t in tracks:
        i = int(np.searchsorted(t.times, s - 0.05))
        if i < len(t.times) and abs(t.times[i] - s) < 0.05:
            out.append((t.track_id, t.boxes[i]))
    return out


def pairs(people: list, tracks: list) -> dict[int, int]:
    """labelled person -> track, each used once, best overlap first."""
    if not people or not tracks:
        return {}
    boxes = np.array([b for _, b in tracks])
    cands = sorted(((-v, i, j) for i, (_, b) in enumerate(people) for j, v in enumerate(_iou(np.array(b, float), boxes))
                    if v >= MIN_IOU))
    got: dict[int, int] = {}
    for _, i, j in cands:
        if i not in got and j not in got.values():
            got[i] = j
    return got


def one_clip(clip: str, camera: str, out: str) -> dict:
    times, res = np.load(Path(out) / f"{clip}.npz")["frame_times"], {}
    truth = {s: people for s, people in labels(clip).items() if times[0] + 1 <= s <= times[-1]}
    area = Area(camera, tuple(map(tuple, PLACES[camera])))
    for way in WAYS:
        tracks = follow(Path(out) / f"{clip}.npz", way)
        n = {k: [0, 0] for k in ("all", "small", "place", "place_small")}
        held: dict[str, dict[int, int]] = {}
        for s, people in truth.items():
            here = at_second(tracks, s)
            got = pairs(people, here)
            for i, (oid, b) in enumerate(people):
                small = b[3] - b[1] < SMALL_PX
                placed = bool(area.contains(np.array([[(b[0] + b[2]) / 2, b[3]]]))[0])
                for k, yes in (("all", True), ("small", small), ("place", placed), ("place_small", small and placed)):
                    if yes:
                        n[k][0] += i in got
                        n[k][1] += 1
                if i in got:
                    tid = here[got[i]][0]
                    held.setdefault(oid, {})[tid] = held.setdefault(oid, {}).get(tid, 0) + 1
        n["one_piece"] = [sum(max(v.values()) for v in held.values()), sum(sum(v.values()) for v in held.values())]
        n["tracks"] = [len(tracks), 0]
        res[way] = n
    return {"clip": clip, "camera": camera, "ways": res}


def score(args) -> int:
    todo = [(c, cam, args.out) for c, cam in clips() if (Path(args.out) / f"{c}.npz").exists()]
    with ProcessPoolExecutor(3) as pool:
        got = list(pool.map(one_clip, *zip(*todo, strict=True)))
    table = {}
    for way in WAYS:
        row = {}
        for k in ("place_small", "place", "small", "all", "one_piece"):
            per = {}
            for cam in PLACES:
                a, b = np.sum([g["ways"][way][k] for g in got if g["camera"] == cam] or [[0, 0]], axis=0)
                per[cam] = [int(a), int(b)]
            shares = [a / b for a, b in per.values() if b]
            row[k] = {"cameras": per, "share": round(float(np.mean(shares)), 3) if shares else None}
        row["tracks"] = int(sum(g["ways"][way]["tracks"][0] for g in got))
        table[way] = row
        print(way, "tracks", row["tracks"])
        for k in ("place_small", "place", "small", "all", "one_piece"):
            print(f"   {k:12} {row[k]['share']}  " + "  ".join(f"{c} {a}/{b}" for c, (a, b) in row[k]["cameras"].items()))
    (Path(args.out) / "score.json").write_text(json.dumps({"clips": [c for c, *_ in todo], "ways": table}, indent=1) + "\n")
    return 0


def extra_tracks(clip: str, camera: str, out: str, way: str) -> list[tuple]:
    """People this way follows for 2 seconds or more, of whom today's way sees nothing."""
    old = follow(Path(out) / f"{clip}.npz", "today")
    extra = []
    for t in follow(Path(out) / f"{clip}.npz", way):
        if t.times[-1] - t.times[0] < 2:
            continue
        seconds = [s for s in range(int(np.ceil(t.times[0])), int(t.times[-1]) + 1) if at_second([t], s)]
        met = sum(any(_iou(at_second([t], s)[0][1], np.array([b]))[0] >= MIN_IOU for _, b in at_second(old, s))
                  for s in seconds)
        if seconds and met == 0:
            i = len(t.times) // 2
            extra.append((clip, camera, float(t.times[i]), t.boxes[i].tolist(), round(float(t.times[-1] - t.times[0]), 1)))
    return extra


def sheet(args) -> int:
    make_sheet([(c, cam, args.out, args.way) for c, cam in clips() if (Path(args.out) / f"{c}.npz").exists()], args)
    return 0


def make_sheet(todo: list[tuple], args) -> None:
    with ProcessPoolExecutor(3) as pool:
        found = [x for part in pool.map(extra_tracks, *zip(*todo, strict=True)) for x in part]
    per_cam: dict[str, int] = {}
    for x in found:
        per_cam[x[1]] = per_cam.get(x[1], 0) + 1
    rng = np.random.default_rng(20261224)
    pick = [found[i] for i in rng.permutation(len(found))[:args.count]]
    tiles = []
    for n, (clip, _, t, b, _) in enumerate(pick):
        cap = cv2.VideoCapture(str(video_of(clip, args.videos)))
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, frame = cap.read()
        cap.release()
        side = int(max(110, 2.2 * (b[3] - b[1])))
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        x = int(np.clip(cx - side / 2, 0, frame.shape[1] - side))
        y = int(np.clip(cy - side / 2, 0, frame.shape[0] - side))
        tile = cv2.resize(frame[y:y + side, x:x + side], (260, 260), interpolation=cv2.INTER_CUBIC)
        k = 260 / side
        cv2.rectangle(tile, (int((b[0] - x) * k) - 3, int((b[1] - y) * k) - 3), (int((b[2] - x) * k) + 3, int((b[3] - y) * k) + 3),
                      (0, 220, 255), 1)
        cv2.putText(tile, str(n + 1), (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        tiles.append(tile)
    for p in range(0, len(tiles), 30):
        page = tiles[p:p + 30] + [np.zeros((260, 260, 3), np.uint8)] * (30 - len(tiles[p:p + 30]))
        cv2.imwrite(str(Path(args.out) / f"extra_{args.way}_{p // 30 + 1}.jpg"),
                    np.vstack([np.hstack(page[r:r + 6]) for r in range(0, 30, 6)]))
    (Path(args.out) / f"extra_{args.way}.json").write_text(json.dumps({"extra": len(found), "per_camera": per_cam,
                                                                       "looked_at": pick}, indent=1) + "\n")
    print(args.way, "extra tracks:", len(found), per_cam, "pictures:", len(pick))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["detect", "score", "sheet"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--videos", nargs="*", default=[])
    ap.add_argument("--clips", nargs="*")
    ap.add_argument("--max-seconds", type=float, default=WINDOW_S)
    ap.add_argument("--work-min", type=float, default=35.0)
    ap.add_argument("--way", choices=[w for w in WAYS if w != "today"], default="place")
    ap.add_argument("--count", type=int, default=60)
    args = ap.parse_args()
    return {"detect": detect, "score": score, "sheet": sheet}[args.mode](args)


if __name__ == "__main__":
    sys.exit(main())
