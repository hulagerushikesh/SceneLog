"""Is the newer detector better? (planning/NEW_DETECTOR.md)

``feed`` settles how the picture is given to it. ``detect`` reads the old
tuning clips once and keeps every detection. ``settle`` finds the one cut-off,
from vehicles only. ``speed`` times both detectors on the same short pieces,
in turn. ``score`` works out the rule's numbers against today's saved
detections, and ``sheet`` makes pictures of 60 random extra tracks to look at
by eye (kept on this laptop, never published).

Usage (isolated, it reads downloaded video and labels)::

    .venv/bin/python -I scripts/new_detector.py feed --videos DIR --out runs/newdet
    .venv/bin/python -I scripts/new_detector.py detect --videos DIR --out runs/newdet
    .venv/bin/python -I scripts/new_detector.py settle --out runs/newdet
    .venv/bin/python -I scripts/new_detector.py speed --videos DIR --out runs/newdet
    .venv/bin/python -I scripts/new_detector.py score --out runs/newdet
    .venv/bin/python -I scripts/new_detector.py sheet --videos DIR --out runs/newdet
"""
from __future__ import annotations

import argparse
import json
import resource
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import closer_look as first  # noqa: E402
import closer_second as second  # noqa: E402
import size_check  # noqa: E402
from chip_check import heat  # noqa: E402
from scenelog.tracking import COCO_VEHICLE, _iou, detect_size, detect_views, frames, make_detector, probe  # noqa: E402

MODEL = ROOT.parent / "scenelog-data/models/detector/rfdetr_small.onnx"
TODAY = ROOT / "runs/chip_dets"
FPS, SIDE, KEEP, SAME_BOX = 5, 512, 0.03, 0.45  # SAME_BOX: today's detector drops doubles at the same overlap
CLASSES = {1: 0, 3: 2, 4: 3, 6: 5, 8: 7}  # its class numbers -> today's: person, car, motorcycle, bus, truck
MEAN, STD = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)
SURE = 0.5  # the follower's own line between a sure and an unsure detection
NEW = 4
first.WAYS["new"] = (FPS, {NEW})  # closer_look's helpers then follow either detector's rows


class NewDetector:
    """RF-DETR small on the graphics chip. ``detect`` takes a 512 x 512 RGB picture and gives
    (class, score, box as shares of the picture)."""

    def __init__(self, evened: bool, cache: Path) -> None:
        import onnxruntime as ort

        cache.mkdir(parents=True, exist_ok=True)
        o = ort.SessionOptions()
        o.log_severity_level = 3
        for name, n in (("batch_size", 1), ("height", SIDE), ("width", SIDE)):
            o.add_free_dimension_override_by_name(name, n)
        self.session = ort.InferenceSession(str(MODEL), o, providers=[("CoreMLExecutionProvider", {
            "ModelFormat": "MLProgram", "MLComputeUnits": "CPUAndGPU", "RequireStaticInputShapes": "1",
            "ModelCacheDirectory": str(cache)}), "CPUExecutionProvider"])
        self.evened = evened

    def detect(self, picture: np.ndarray) -> list[list[float]]:
        x = picture.astype(np.float32) / 255
        if self.evened:
            x = (x - MEAN) / STD
        return self.boxes(*self.session.run(["pred_boxes", "logits"], {"pixel_values": x.transpose(2, 0, 1)[None]}))

    def boxes(self, boxes: np.ndarray, logits: np.ndarray) -> list[list[float]]:
        p = 1 / (1 + np.exp(-logits[0].astype(float)))
        cls, score = p.argmax(1), p.max(1)
        out: list[list[float]] = []
        for i in np.argsort(-score):
            if score[i] < KEEP:
                break
            cx, cy, w, h = boxes[0][i].astype(float)
            b = np.array([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2])
            if out and _iou(b, np.array([r[2:] for r in out])).max() >= SAME_BOX:
                continue
            out.append([int(cls[i]), float(score[i]), *b])
        return [[CLASSES[r[0]], *r[1:]] for r in out if r[0] in CLASSES]


def clips() -> list[tuple[str, str]]:
    """The 11 tuning clips with labelled people."""
    return [(c, cam) for c, cam in first.clips() if (ROOT / "runs/closer" / f"{c}.npz").exists()]


def first_of_each() -> list[tuple[str, str]]:
    return list({cam: (c, cam) for c, cam in reversed(clips())}.values())[::-1]


def settings(args) -> dict:
    f = Path(args.out) / "settings.json"
    return json.loads(f.read_text()) if f.exists() else {}


def keep_setting(args, **new) -> None:
    (Path(args.out) / "settings.json").write_text(json.dumps(settings(args) | new, indent=1) + "\n")


def today(clip: str) -> tuple[np.ndarray, np.ndarray]:
    z = np.load(TODAY / f"{clip}.npz")
    return z["rows"], z["frame_times"]


def is_vehicle(rows: np.ndarray) -> np.ndarray:
    return np.isin(rows[:, 1], list(COCO_VEHICLE))


def feed(args) -> int:
    """Both ways of giving it the picture, on 20 pictures, against today's sure vehicles."""
    pictures = []
    for (clip, _), n in zip(first_of_each(), (7, 7, 6), strict=True):
        video, (rows, _) = str(first.video_of(clip, args.videos)), today(clip)
        info = probe(video)
        size = np.array([info.width, info.height] * 2)
        for t in np.linspace(5, 290, n).round():
            want = rows[(np.abs(rows[:, 0] - t) < 0.01) & is_vehicle(rows) & (rows[:, 2] >= SURE)][:, 3:7]
            pictures.append((next(frames(video, FPS, (SIDE, SIDE), float(t), 1)), want, size))
    out = {}
    for evened in (False, True):
        detector, both, ours, theirs = NewDetector(evened, Path(args.out) / "cache"), 0, 0, 0
        for picture, want, size in pictures:
            got = np.array([r[2:] * size for r in map(np.array, detector.detect(picture)) if r[0] in COCO_VEHICLE and r[1] >= SURE])
            hit = sum(_iou(b, got).max() >= SURE for b in want) if len(got) else 0
            both, ours, theirs = both + hit, ours + len(want), theirs + len(got)
        out["evened" if evened else "plain"] = {"agree": int(both), "today": ours, "new": theirs,
                                                "agreement": round(2 * both / max(ours + theirs, 1), 3)}
    better = max(out, key=lambda k: out[k]["agreement"])
    keep_setting(args, feed=out, evened=better == "evened")
    print(json.dumps(out, indent=1), "->", better)
    return 0


def detect(args) -> int:
    detector, t_all = NewDetector(settings(args)["evened"], Path(args.out) / "cache"), time.perf_counter()
    for clip, camera in clips():
        f = Path(args.out) / f"{clip}.npz"
        if f.exists():
            continue
        if time.perf_counter() - t_all > args.work_min * 60:
            print("time to rest; run again for the rest")
            break
        video, t0 = str(first.video_of(clip, args.videos)), time.perf_counter()
        info = probe(video)
        size, rows, times = np.array([info.width, info.height] * 2), [], []
        for n, picture in enumerate(frames(video, FPS, (SIDE, SIDE))):
            times.append(n / FPS)
            rows += [[n / FPS, c, s, *(np.array(b) * size)] for c, s, *b in detector.detect(picture)]
        np.savez_compressed(f, rows=np.array(rows, float).reshape(-1, 7), frame_times=np.array(times))
        print(json.dumps({"clip": clip, "seconds": round(time.perf_counter() - t0, 1), "video_s": len(times) / FPS,
                          "heat": heat(), "memory_gb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2)}),
              flush=True)
    return 0


def settle(args) -> int:
    """The score at which it gives as many vehicle boxes as today's detector gives sure ones."""
    n, scores = 0, []
    for clip, _ in first_of_each():
        rows = today(clip)[0]
        n += int((is_vehicle(rows) & (rows[:, 2] >= SURE)).sum())
        new = np.load(Path(args.out) / f"{clip}.npz")["rows"]
        scores.append(new[is_vehicle(new), 2])
    s = np.sort(np.concatenate(scores))[::-1]
    cut = float(s[min(n, len(s)) - 1])
    keep_setting(args, cut_off=round(cut, 4), vehicle_boxes=n)
    print("vehicle boxes:", n, "cut-off:", round(cut, 4))
    return 0


def side_by_side(args) -> Path:
    """Both detectors' rows in one file per clip, the newer one's scores put on today's scale."""
    out, k = Path(args.out) / "both", SURE / settings(args)["cut_off"]
    out.mkdir(exist_ok=True)
    for clip, _ in clips():
        (a, times), z = today(clip), np.load(Path(args.out) / f"{clip}.npz")
        b, n = z["rows"].copy(), min(len(times), len(z["frame_times"]))
        b[:, 2] = np.minimum(1, b[:, 2] * k)
        b = b[b[:, 2] >= 0.1]
        rows = np.vstack([np.column_stack([a, np.full(len(a), first.WHOLE)]), np.column_stack([b, np.full(len(b), NEW)])])
        np.savez_compressed(out / f"{clip}.npz", rows=rows[rows[:, 0] <= times[n - 1]], frame_times=times[:n])
        (out / "new").mkdir(exist_ok=True)
        np.savez_compressed(out / "new" / f"{clip}.npz", rows=b, frame_times=z["frame_times"])
    return out


def speed(args) -> int:
    """Both detectors on the same 30 seconds of six clips, taking turns at going first."""
    new, old = NewDetector(settings(args)["evened"], Path(args.out) / "cache"), make_detector(str(first.DETECTOR))
    spent = {"today": 0.0, "new": 0.0}

    def read(who: str, video: str, info) -> None:
        if who == "today":
            assert detect_size(info, old.input_size)
            for _ in detect_views(old, video, info, FPS, [], 60, 30):
                pass
        else:
            for picture in frames(video, FPS, (SIDE, SIDE), 60, 30):
                new.detect(picture)

    todo = [str(first.video_of(c, args.videos)) for c, _ in clips()[::2]]
    for who in spent:  # the first pictures are always slow
        read(who, todo[0], probe(todo[0]))
    for i, video in enumerate(todo):
        info = probe(video)
        for who in list(spent)[::-1] if i % 2 else spent:
            t0 = time.perf_counter()
            read(who, video, info)
            spent[who] += time.perf_counter() - t0
    out = {"seconds": {w: round(s, 1) for w, s in spent.items()}, "video_s": 30 * len(todo),
           "ratio": round(spent["new"] / spent["today"], 2), "heat": heat(),
           "memory_gb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2)}
    (Path(args.out) / "speed.json").write_text(json.dumps(out) + "\n")
    print(out)
    return 0


def score(args) -> int:
    both = side_by_side(args)
    names, cams = zip(*clips(), strict=True)
    n = len(names)
    with ProcessPoolExecutor(3) as pool:
        got = list(pool.map(second.held, names, cams, [both] * n, ["new"] * n))
        sizes = {w: list(pool.map(size_check.one_clip, names, [str(d)] * n, [0.1] * n))
                 for w, d in (("today", TODAY), ("new", both / "new"))}
    out: dict = {"settings": settings(args), **second.summed(got, ("today", "new")), "found_by_size": {}}
    for w, parts in sizes.items():
        table = {f"{kind} {lo}+": np.sum([p.get(f"{kind}|{i}", [0, 0]) for p in parts], axis=0).tolist()
                 for kind in ("person", "vehicle") for i, lo in enumerate(size_check.BINS[:-1])}
        big = np.sum([v for k, v in table.items() if k.startswith("vehicle") and int(k.split()[1][:-1]) >= 40], axis=0)
        out["found_by_size"][w] = table | {"vehicle 40 and up": [*big.tolist(), round(float(big[0] / big[1]), 4)]}
    (Path(args.out) / "score.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out))
    return 0


def sheet(args) -> int:
    args.way = "new"
    first.make_sheet([(c, cam, str(Path(args.out) / "both"), "new") for c, cam in clips()], args)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    modes = {"feed": feed, "detect": detect, "settle": settle, "speed": speed, "score": score, "sheet": sheet}
    ap.add_argument("mode", choices=list(modes))
    ap.add_argument("--out", required=True)
    ap.add_argument("--videos", nargs="*", default=[])
    ap.add_argument("--work-min", type=float, default=35.0)
    ap.add_argument("--count", type=int, default=60)
    args = ap.parse_args()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    return modes[args.mode](args)


if __name__ == "__main__":
    sys.exit(main())
