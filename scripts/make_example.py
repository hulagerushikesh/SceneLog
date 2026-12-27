"""Make the short example video that comes with the Mac app, with every head blurred.

Whoever has just installed SceneLog has no video at hand. The example is a piece
of the MEVA dataset (Kitware and IARPA, CC BY 4.0): under four minutes at a
college drop-off, where cars stop. Heads are blurred in the file itself,
in every picture, from the saved sightings and from a fresh search.

Usage::

    .venv/bin/python -I scripts/make_example.py --videos ../scenelog-data/meva-video-test
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cv2  # noqa: E402
import imageio_ffmpeg  # noqa: E402

from scenelog.files import detector_file  # noqa: E402
from scenelog.media import blurred  # noqa: E402
from scenelog.redact import boxes_from_detector, boxes_from_sightings  # noqa: E402
from scenelog.tracking import Detections, make_detector  # noqa: E402

PARTS = [("2018-03-15.15-35-00.15-40-00.school.G336", 98.0, 300.0), ("2018-03-15.15-40-00.15-45-00.school.G336", 0.0, 28.0)]
FPS, SIZE = 15, (1280, 720)
ABOUT = {
    "video": "Example drop-off.mp4", "camera": "Example: college drop-off", "existing": False, "at": 60, "started": "2018-03-15T15:36:38",
    "credit": "MEVA dataset, Kitware Inc. and IARPA, CC BY 4.0 (mevadata.org). Shortened, made smaller, and heads blurred.",
    "places": [{"type": "area", "name": "Drop-off", "look_for": ["vehicle"], "alert": {"minutes": 1},
                "polygon": [[0, 533], [300, 490], [500, 467], [900, 467], [1280, 480], [1280, 720], [0, 720]]}]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--videos", type=Path, required=True)
    ap.add_argument("--dets", type=Path, default=ROOT / "runs/gate_dets")
    ap.add_argument("--out", type=Path, default=ROOT / "example")
    args = ap.parse_args()
    args.out.mkdir(exist_ok=True)
    detector, out, n = make_detector(str(detector_file(ROOT))), args.out / ABOUT["video"], 0
    proc = subprocess.Popen(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{SIZE[0]}x{SIZE[1]}",
         "-r", str(FPS), "-i", "-", "-c:v", "hevc_videotoolbox", "-tag:v", "hvc1", "-b:v", "750k", "-pix_fmt", "yuv420p", "-an",
         "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for name, a, b in PARTS:
        dets, cap = Detections.load(str(args.dets / f"{name}.npz")), cv2.VideoCapture(str(args.videos / f"{name}.r13.avi"))
        cap.set(cv2.CAP_PROP_POS_MSEC, a * 1000)
        due = a
        while due < b:
            t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if not cap.grab():
                break
            if t + 0.01 < due:
                continue
            _, frame = cap.retrieve()
            people = boxes_from_sightings(dets, t) + boxes_from_detector(detector, cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            proc.stdin.write(cv2.resize(blurred(frame, people), SIZE, interpolation=cv2.INTER_AREA).tobytes())
            due += 1 / FPS
            n += 1
        cap.release()
    proc.stdin.close()
    if proc.wait():
        raise SystemExit("The example could not be written")
    (args.out / "example.json").write_text(json.dumps(ABOUT, indent=1) + "\n")
    print(f"{out}  {n} pictures, {n / FPS:.0f} s, {out.stat().st_size / 1e6:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
