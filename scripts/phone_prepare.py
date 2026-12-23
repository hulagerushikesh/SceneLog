"""Get a phone recording ready the day it arrives (planning/PHONE_READY.md).

Writes, into ``--out`` (kept on the laptop, never committed):

* ``video.json``: size, length, frame rate, HDR, which way up, when recording
  started, and plain warnings (too short, portrait, 4K, no start time).
* ``still.jpg`` and ``still_grid.jpg``: one full-size picture, and the same with
  a labelled grid every 100 pixels, for drawing the bay outline as numbers.
* ``home_view.npy``: the camera's home view, so the run pauses if the phone is
  knocked.
* ``sheets/sheet-NN.jpg``: contact sheets, 12 small pictures each, one every
  ``--every`` seconds with the clock time on each, for counting visits by eye
  before anything runs.

Usage (isolated, it reads a video file)::

    .venv/bin/python -I scripts/phone_prepare.py --video ~/Downloads/IMG_1234.MOV --out runs/phone_prep
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.phone import video_facts  # noqa: E402
from scenelog.tracking import VideoInfo, detect_size, frames  # noqa: E402
from scenelog.view import edges  # noqa: E402

THUMB_W = 480
COLS, ROWS = 4, 3


def label(img: Image.Image, text: str) -> None:
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = d.textbbox((6, 4), text)
    d.rectangle((x0 - 3, y0 - 2, x1 + 3, y1 + 2), fill=(0, 0, 0))
    d.text((6, 4), text, fill=(255, 255, 0))


def grid(img: Image.Image, step: int = 100) -> Image.Image:
    g = img.copy()
    d = ImageDraw.Draw(g)
    w, h = g.size
    for x in range(0, w, step):
        d.line((x, 0, x, h), fill=(255, 255, 0) if x % 500 == 0 else (0, 255, 255), width=1)
        d.text((x + 2, 2), str(x), fill=(255, 255, 0))
    for y in range(0, h, step):
        d.line((0, y, w, y), fill=(255, 255, 0) if y % 500 == 0 else (0, 255, 255), width=1)
        d.text((2, y + 2), str(y), fill=(255, 255, 0))
    return g


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--every", type=float, default=30.0, help="seconds between contact-sheet pictures")
    ap.add_argument("--still-at", type=float, default=60.0, help="seconds into the video for the still")
    ap.add_argument("--start", help="when recording started, 'YYYY-MM-DD HH:MM:SS' (default: from the file)")
    args = ap.parse_args()

    f = video_facts(args.video)
    started = dt.datetime.fromisoformat(args.start) if args.start else f.started
    out = Path(args.out)
    (out / "sheets").mkdir(parents=True, exist_ok=True)
    about = {"video": Path(args.video).name, "size": [f.width, f.height], "codec": f.codec, "fps": round(f.fps, 2),
             "variable_fps": f.variable_fps, "rotation": f.rotation, "hdr": f.hdr,
             "minutes": round(f.duration_s / 60, 1), "started": started.isoformat(sep=" ") if started else None,
             "warnings": f.warnings}
    (out / "video.json").write_text(json.dumps(about, indent=1) + "\n")
    print(json.dumps(about, indent=1), flush=True)

    at = min(args.still_at, max(0.0, f.duration_s - 1))
    full = next(frames(args.video, 1.0, (f.width, f.height), start_s=at, duration_s=1.5))
    still = Image.fromarray(full)
    still.save(out / "still.jpg", quality=90)
    grid(still).save(out / "still_grid.jpg", quality=90)
    small = detect_size(VideoInfo(f.width, f.height, f.fps, f.duration_s), 640)  # what the run looks at
    np.save(out / "home_view.npy", edges(np.asarray(still.resize(small, Image.BILINEAR))))

    th = (THUMB_W, int(round(THUMB_W * f.height / f.width / 2)) * 2)
    sheet, n_sheet, k = None, 0, 0
    for n, fr in enumerate(frames(args.video, 1.0 / args.every, th)):
        s = n * args.every
        if sheet is None:
            sheet = Image.new("RGB", (th[0] * COLS, th[1] * ROWS))
        img = Image.fromarray(fr)
        clock = (started + dt.timedelta(seconds=s)).strftime("%H:%M:%S") if started else f"+{int(s) // 60}:{int(s) % 60:02d}"
        label(img, clock)
        sheet.paste(img, ((k % COLS) * th[0], (k // COLS) * th[1]))
        k += 1
        if k == COLS * ROWS:
            sheet.save(out / "sheets" / f"sheet-{n_sheet:02d}.jpg", quality=85)
            sheet, n_sheet, k = None, n_sheet + 1, 0
    if sheet is not None:
        sheet.save(out / "sheets" / f"sheet-{n_sheet:02d}.jpg", quality=85)
        n_sheet += 1
    print(json.dumps({"sheets": n_sheet, "every_s": args.every}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
