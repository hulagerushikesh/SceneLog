"""Apply the detector rule in docs/MODEL_CHOICE.md on dev clips.

For each candidate detector: speed (frames per second for resize + detect) and
the share of labelled people and vehicles it finds on 200 dev frames drawn at
random (seed 20261220). Labelled objects must be at least 20 pixels tall; a
find needs box overlap (IoU) of at least 0.5 and the same kind.

Usage (isolated, it reads downloaded data)::

    .venv/bin/python -I scripts/choose_detector.py --videos DIR --labels DIR \
        --out runs/detector_choice.json DET1.onnx DET2.onnx ...
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.crops import frame_at  # noqa: E402
from scenelog.matching import iou  # noqa: E402
from scenelog.meva import Clip, is_vehicle, load_geometry, load_types  # noqa: E402
from scenelog.tracking import COCO_PERSON, detect_size, make_detector, probe  # noqa: E402

SEED = 20261220
N_FRAMES = 200
MIN_HEIGHT = 20
MIN_IOU = 0.5
MIN_FPS = 5.0
TIE_POINTS = 2.0
KITWARE = "annotation/DIVA-phase-2/MEVA/kitware"


def label_file(roots: list[Path], clip: str, ext: str) -> Path:
    """Find a clip's label file in any of the label folders (labels, boxes)."""
    for root in roots:
        hits = list((root / KITWARE).glob(f"*/*/{clip}.{ext}.yml"))
        if hits:
            return hits[0]
    raise FileNotFoundError(f"{clip}.{ext}.yml")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("detectors", nargs="+")
    ap.add_argument("--videos", required=True)
    ap.add_argument("--labels", required=True, nargs="+", help="label folder(s): labels and boxes")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    sel = json.loads((ROOT / "selection/clips.json").read_text())
    dev = [e["clip"] for e in sel["dev"]]
    labels = [Path(p) for p in args.labels]
    rng = random.Random(SEED)

    # Ground truth per clip: frame -> list of (kind, box), objects >= 20 px tall.
    truth: dict[str, dict[int, list]] = {}
    infos = {}
    for clip in dev:
        video = next(Path(args.videos).glob(f"{clip}*.avi"))
        infos[clip] = (video, probe(str(video)))
        types = load_types(label_file(labels, clip, "types"))
        geom = load_geometry(label_file(labels, clip, "geom"))
        frames: dict[int, list] = {}
        for oid, boxes in geom.items():
            t = types.get(oid, "")
            kind = "vehicle" if is_vehicle(t) else "person" if t.lower() == "person" else None
            if kind is None:
                continue
            for f, b in boxes.items():
                if b[3] - b[1] >= MIN_HEIGHT:
                    frames.setdefault(f, []).append((kind, b))
        truth[clip] = frames

    pool = [(c, f) for c in dev for f in sorted(truth[c])]
    sample = sorted(rng.sample(pool, min(N_FRAMES, len(pool))))
    print(f"{len(sample)} frames, {sum(len(truth[c][f]) for c, f in sample)} labelled objects")

    # Decode each sampled frame once, kept at 640 px on the long side.
    cache = []
    for clip, f in sample:
        video, info = infos[clip]
        full = frame_at(str(video), f / info.fps, (info.width, info.height))
        w, h = detect_size(info, 640)
        cache.append((clip, f, info, Image.fromarray(full).resize((w, h), Image.BILINEAR)))

    results = []
    for det_path in args.detectors:
        det = make_detector(det_path)
        found = total = 0
        by_kind = {"person": [0, 0], "vehicle": [0, 0]}
        spent = 0.0
        for clip, f, info, img640 in cache:
            dw, dh = detect_size(info, det.input_size)
            t0 = time.perf_counter()
            frame = np.asarray(img640.resize((dw, dh), Image.BILINEAR))
            dets = det.detect(frame)
            spent += time.perf_counter() - t0
            sx, sy = info.width / dw, info.height / dh
            pred = [("person" if d.class_id in COCO_PERSON else "vehicle",
                     tuple(d.xyxy * np.array([sx, sy, sx, sy]))) for d in dets if d.score >= 0.3]
            used = set()
            for kind, box in truth[clip][f]:
                total += 1
                by_kind[kind][1] += 1
                best = max(((iou(box, pb), i) for i, (pk, pb) in enumerate(pred)
                            if pk == kind and i not in used), default=(0.0, -1))
                if best[0] >= MIN_IOU:
                    used.add(best[1])
                    found += 1
                    by_kind[kind][0] += 1
        fps = len(cache) / spent if spent else 0.0
        results.append({
            "detector": Path(det_path).name,
            "frames_per_second": round(fps, 1),
            "found_share": round(100 * found / max(total, 1), 1),
            "person_found": f"{by_kind['person'][0]}/{by_kind['person'][1]}",
            "vehicle_found": f"{by_kind['vehicle'][0]}/{by_kind['vehicle'][1]}",
            "passes_speed_gate": fps >= MIN_FPS,
        })
        print(results[-1])

    passing = [r for r in results if r["passes_speed_gate"]]
    pick = None
    if passing:
        top = max(r["found_share"] for r in passing)
        close = [r for r in passing if top - r["found_share"] <= TIE_POINTS]
        pick = max(close, key=lambda r: r["frames_per_second"])["detector"]
    out = {"rule": "docs/MODEL_CHOICE.md", "seed": SEED, "frames": len(cache),
           "results": results, "chosen": pick}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, indent=2) + "\n")
    print("chosen:", pick)
    return 0


if __name__ == "__main__":
    sys.exit(main())
