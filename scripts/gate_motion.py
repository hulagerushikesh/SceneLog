"""Help the builder count tuning clips by hand: find moments with motion at the gate.

Independent of the detector and tracker: ffmpeg decodes the clip small, and
plain frame differences inside a band around the gate line mark "something
moved here". For each such moment, five still crops of the gate area are put
in a row, so a person can judge whether a vehicle crossed and which way.
One sheet per clip, plus a JSON list of the moments.

Usage (isolated, it reads downloaded video)::

    .venv/bin/python -I scripts/gate_motion.py CLIP.avi CAMERA OUT_DIR
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.crops import frame_at  # noqa: E402
from scenelog.gate import Gate  # noqa: E402
from scenelog.tracking import probe  # noqa: E402

FPS, SMALL_W = 5, 480
BAND_PX, THRESH, MIN_GAP_S = 90, 12.0, 2.0


def band_mask(gate: Gate, w: int, h: int, scale: float) -> np.ndarray:
    ys, xs = np.mgrid[0:h, 0:w]
    pts = np.stack([xs.ravel() / scale, ys.ravel() / scale], axis=1)
    d = np.abs(gate.signed(pts))
    u = gate.along(pts)
    return ((d <= BAND_PX) & (u >= -0.25) & (u <= 1.25)).reshape(h, w)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("camera")
    ap.add_argument("out")
    ap.add_argument("--scene", help="use the first line in this scene file instead of the camera's gate")
    args = ap.parse_args()
    import imageio_ffmpeg

    if args.scene:
        place = next(p for p in json.loads(Path(args.scene).read_text())["places"] if p["type"] == "line")
        gate = Gate.from_json(args.camera, place)
    else:
        gates = json.loads((ROOT / "selection/gates.json").read_text())
        gate = Gate.from_json(args.camera, gates[args.camera])
    info = probe(args.video)
    scale = SMALL_W / info.width
    sw, sh = SMALL_W, int(round(info.height * scale / 2)) * 2
    mask = band_mask(gate, sw, sh, scale)
    gen = imageio_ffmpeg.read_frames(args.video, output_params=["-vf", f"fps={FPS},scale={sw}:{sh}"])
    next(gen)
    prev, act = None, []
    for buf in gen:
        f = np.frombuffer(buf, dtype=np.uint8).reshape(sh, sw, 3).mean(axis=2).astype(np.int16)
        act.append(0.0 if prev is None else float(np.abs(f - prev)[mask].mean() * 10))
        prev = f
    gen.close()
    act = np.array(act)
    # adaptive threshold, and at least 3 active frames in a row: video key frames
    # every 10 s give one-frame jumps in difference that are not motion
    raw = act > max(THRESH, 3 * float(np.median(act)))
    on = raw.copy()
    for i in range(len(raw)):
        lo, hi = max(0, i - 2), min(len(raw), i + 3)
        on[i] = raw[i] and any(raw[j:j + 3].all() for j in range(lo, hi - 2) if j + 3 <= len(raw))
    moments, start = [], None
    for i, a in enumerate(on):
        t = i / FPS
        if a and start is None:
            start, last = t, t
        elif a:
            last = t
        if start is not None and (not a and t - last > MIN_GAP_S or i == len(on) - 1):
            moments.append((max(0.0, start - 1), min(info.duration_s or t, last + 1)))
            start = None

    # crop window around the gate, 16:9, at least 640 px wide
    (ax, ay), (bx, by) = gate.a, gate.b
    cx, cy = (ax + bx) / 2, (ay + by) / 2
    ww = max(640.0, abs(bx - ax) * 2.5, abs(by - ay) * 2.5 * 16 / 9)
    wh = ww * 9 / 16
    x0 = int(min(max(0, cx - ww / 2), info.width - ww))
    y0 = int(min(max(0, cy - wh / 2), info.height - wh))
    box = (x0, y0, int(x0 + ww), int(y0 + wh))
    tw, th = 256, 144
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for k, (t0, t1) in enumerate(moments):
        ts = np.linspace(t0, t1, 5)
        row = Image.new("RGB", (tw * 5 + 120, th), (20, 20, 20))
        d = ImageDraw.Draw(row)
        d.text((6, 6), f"#{k}", fill=(255, 255, 0))
        d.text((6, 26), f"{t0:.0f}-{t1:.0f}s", fill=(255, 255, 255))
        for j, t in enumerate(ts):
            try:
                fr = frame_at(args.video, float(t), (info.width, info.height))
            except StopIteration:
                continue
            im = Image.fromarray(fr)
            dd = ImageDraw.Draw(im)
            dd.line((ax, ay, bx, by), fill=(255, 0, 0), width=6)
            ipx, ipy = gate.in_point
            dd.ellipse((ipx - 12, ipy - 12, ipx + 12, ipy + 12), fill=(0, 255, 0))
            row.paste(im.crop(box).resize((tw, th)), (120 + j * tw, 0))
        rows.append(row)
    sheet = Image.new("RGB", (tw * 5 + 120, max(1, len(rows)) * th), (0, 0, 0))
    for k, r in enumerate(rows):
        sheet.paste(r, (0, k * th))
    name = Path(args.video).name.split(".r13")[0]
    sheet.save(out / f"{name}.jpg", quality=80)
    (out / f"{name}.json").write_text(json.dumps({"moments": moments, "box": box}, indent=1))
    print(name, len(moments), "moments")
    return 0


if __name__ == "__main__":
    sys.exit(main())
