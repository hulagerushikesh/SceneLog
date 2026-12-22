"""Make the gate-log demo video from the fresh blind test, with people's heads blurred.

Layout (1280x720, 10 frames per second, about 57 s):
  1. a 5-second title card;
  2. every crossing of one fresh-test clip (camera G336), 6 seconds each,
     with the gate line, vehicle boxes and the log filling in beside the video;
  3. 8 seconds of camera G339 while it patrols away from its normal view,
     with the log showing "Not watched (camera moved)";
  4. an 8-second result card and a 5-second credits card.

The G336 clip is picked by a fixed rule (the fresh-test clip with the most
crossings) and all its crossings are shown, so the demo is not a pick of the
best moments. The log rows shown are the ones the log wrote in the test run.

Every frame is blurred at full size before it is scaled or drawn on: heads of
the saved person detections near that moment and of a fresh tiled person
search on the frame (``scenelog.redact``).

Usage (isolated, it reads downloaded video)::

    .venv/bin/python -I scripts/make_gate_demo.py --runs runs/gate_fresh --dets runs/gate_dets \
        --videos DIR --detector yolox_s.onnx --score runs/gate_fresh_score.json \
        --out outputs/demo/scenelog_gate_demo.mp4
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.privacy import blur_heads  # noqa: E402
from scenelog.redact import boxes_from_detector  # noqa: E402
from scenelog.tracking import COCO_PERSON, COCO_VEHICLE, Detections, make_detector  # noqa: E402

W, H, FPS = 1280, 720, 10
VW, VH = 960, 540  # video area, top left
SRC = (1920, 1080)
HALF = 3.0  # seconds shown before and after each crossing
FLASH_S = 2.0
PATROL_START, PATROL_S = 100.0, 8.0
FONT = "/System/Library/Fonts/HelveticaNeue.ttc"
INK, MUTED, BG, PANEL = (245, 247, 248), (170, 180, 186), (22, 27, 31), (32, 38, 43)
IN_COL, OUT_COL, LINE_COL, BOX_COL = (88, 196, 132), (110, 170, 240), (255, 80, 80), (255, 214, 10)
GATE_CLIP = "2018-03-15.15-45-00.15-50-00.school.G336"
PATROL_CLIP = "2018-03-11.16-30-01.16-35-01.school.G339"


def font(size: int, bold: bool = False):
    try:
        return ImageFont.truetype(FONT, size, index=1 if bold else 0)
    except OSError:
        return ImageFont.load_default()


def card(lines) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    fonts = [font(s, b) for _, s, b, _ in lines]
    heights = [f.getbbox("Ag")[3] + s // 2 for f, (_, s, _, _) in zip(fonts, lines)]
    y = (H - sum(heights)) // 2
    for (text, _, _, col), f, h in zip(lines, fonts, heights):
        d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=col)
        y += h
    return img


def boxes_at(dets: Detections, t: float, classes: set[int], min_score: float):
    times = dets.frame_times
    if not len(times):
        return []
    nearest = float(times[int(np.argmin(np.abs(times - t)))])
    if abs(nearest - t) > 0.25:
        return []
    r = dets.rows
    sel = r[(r[:, 0] == nearest) & np.isin(r[:, 1], list(classes)) & (r[:, 2] >= min_score)]
    return [tuple(float(v) for v in row[3:7]) for row in sel]


def read(video: str, start: float, seconds: float):
    import imageio_ffmpeg

    gen = imageio_ffmpeg.read_frames(video, input_params=["-ss", f"{start:.3f}"],
                                     output_params=["-t", f"{seconds}", "-vf", f"fps={FPS}"])
    next(gen)
    try:
        for k, buf in enumerate(gen):
            if k >= int(seconds * FPS):
                break
            yield start + k / FPS, np.frombuffer(buf, dtype=np.uint8).reshape(SRC[1], SRC[0], 3)
    finally:
        gen.close()


def blurred(frame: np.ndarray, t: float, dets: Detections, detector) -> Image.Image:
    people = boxes_at(dets, t, COCO_PERSON, 0.0)
    people += boxes_from_detector(detector, frame)
    return blur_heads(Image.fromarray(frame), people).resize((VW, VH), Image.BICUBIC)


def frame_layout(video: Image.Image, rows, header: str, caption: str, sub: str) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    img.paste(video, (0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((VW, 0, W, VH), fill=PANEL)
    d.text((VW + 20, 18), "Gate log", font=font(28, True), fill=INK)
    d.text((VW + 20, 56), header, font=font(18), fill=MUTED)
    y = 100
    for text, col, new in rows:
        if new:
            d.rectangle((VW + 10, y - 6, W - 10, y + 34), fill=(52, 62, 70))
        d.text((VW + 20, y), text, font=font(22, new), fill=col)
        y += 44
    d.text((24, VH + 26), caption, font=font(30, True), fill=INK)
    d.text((24, VH + 76), sub, font=font(22), fill=MUTED)
    d.text((24, VH + 126), "Video: MEVA dataset (CC BY 4.0). People's heads are blurred.",
           font=font(18), fill=MUTED)
    return img


def gate_scenes(args, detector, put):
    log = json.loads((Path(args.runs) / GATE_CLIP / "gate_log.json").read_text())
    gate = json.loads((ROOT / "selection/gates.json").read_text())[log["camera"]]
    dets = Detections.load(Path(args.dets) / f"{GATE_CLIP}.npz")
    video = str(next(Path(args.videos).glob(f"{GATE_CLIP}*.avi")))
    s = VW / SRC[0]
    (lx1, ly1), (lx2, ly2) = gate["line"]
    crossings = log["crossings"]
    shown: list[dict] = []
    for c in crossings:
        for t, frame in read(video, max(0.0, c["time_s"] - HALF), 2 * HALF):
            img = blurred(frame, t, dets, detector)
            d = ImageDraw.Draw(img)
            crossed = t >= c["time_s"]
            flash = crossed and t - c["time_s"] < FLASH_S
            col = (IN_COL if c["direction"] == "in" else OUT_COL) if flash else LINE_COL
            d.line((lx1 * s, ly1 * s, lx2 * s, ly2 * s), fill=col, width=5 if flash else 3)
            for x1, y1, x2, y2 in boxes_at(dets, t, COCO_VEHICLE, 0.3):
                d.rectangle((x1 * s, y1 * s, x2 * s, y2 * s), outline=BOX_COL, width=2)
            if flash:
                word = "IN" if c["direction"] == "in" else "OUT"
                d.rectangle((lx1 * s - 50, ly1 * s - 52, lx1 * s + 50, ly1 * s - 10), fill=(0, 0, 0))
                f = font(30, True)
                d.text((lx1 * s - d.textlength(word, font=f) / 2, ly1 * s - 50), word, font=f, fill=col)
            done = shown + ([c] if crossed else [])
            rows = [(f"{r['clock']}   {r['direction'].capitalize()}",
                     IN_COL if r["direction"] == "in" else OUT_COL, r is c and flash) for r in done]
            put(frame_layout(img, rows, f"Camera {log['camera']}  ·  {GATE_CLIP[:10]}",
                             f"{GATE_CLIP[:10]}  {c['clock'][:5]}  ·  camera {log['camera']}",
                             "Red line = the gate. A vehicle crossing it is logged In or Out, "
                             "with the time."))
        shown.append(c)


def patrol_scene(args, detector, put):
    log = json.loads((Path(args.runs) / PATROL_CLIP / "gate_log.json").read_text())
    dets = Detections.load(Path(args.dets) / f"{PATROL_CLIP}.npz")
    video = str(next(Path(args.videos).glob(f"{PATROL_CLIP}*.avi")))
    assert log["paused"], "the patrol clip should be paused in the test run"
    for t, frame in read(video, PATROL_START, PATROL_S):
        img = blurred(frame, t, dets, detector)
        d = ImageDraw.Draw(img)
        msg = "Camera turned away: log paused"
        f = font(30, True)
        w = d.textlength(msg, font=f)
        d.rectangle(((VW - w) / 2 - 16, 18, (VW + w) / 2 + 16, 66), fill=(0, 0, 0))
        d.text(((VW - w) / 2, 24), msg, font=f, fill=(255, 180, 80))
        rows = [("Not watched", (255, 180, 80), True), ("(camera moved)", MUTED, False)]
        put(frame_layout(img, rows, f"Camera {log['camera']}  ·  {PATROL_CLIP[:10]}",
                         f"{PATROL_CLIP[:10]}  ·  camera {log['camera']} (a camera that turns)",
                         "When the view no longer matches the camera's normal view, "
                         "nothing is logged; the log says so."))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True)
    ap.add_argument("--dets", required=True)
    ap.add_argument("--videos", required=True)
    ap.add_argument("--detector", required=True)
    ap.add_argument("--score", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    detector = make_detector(args.detector, conf_threshold=0.1)
    score = json.loads(Path(args.score).read_text())
    print("score keys:", sorted(score)[:20], flush=True)

    title = card([
        ("SceneLog: vehicle gate log", 60, True, INK),
        ("A fixed camera watches a gate. SceneLog writes down", 30, False, INK),
        ("every vehicle in or out, with the time.", 30, False, INK),
        ("", 20, False, INK),
        ("Runs on an 8 GB MacBook Air. No cloud, no running cost.", 28, False, MUTED),
    ])
    result = card([
        ("Fresh blind test: 30 minutes of new video, 2 cameras", 36, True, INK),
        ("", 14, False, INK),
        ("13 of 13 crossings logged, right direction, within 3 seconds", 30, False, IN_COL),
        ("No false entries  ·  nothing logged while the camera looked away", 30, False, IN_COL),
        ("Faster than real time: 26 minutes for 30 minutes of video", 30, False, INK),
        ("", 14, False, INK),
        ("Small test: daylight only, and the count was made by the builder", 24, False, MUTED),
        ("(written down before the log ran), not by an independent person.", 24, False, MUTED),
    ])
    credits = card([
        ("Video: MEVA dataset, Kitware Inc. and IARPA, CC BY 4.0", 28, False, INK),
        ("People's heads are blurred in every frame.", 28, False, INK),
        ("Detector YOLOX-S  ·  tracker VisionTrack  ·  github.com/hulagerushikesh/SceneLog",
         22, False, MUTED),
    ])

    import imageio_ffmpeg

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    writer = imageio_ffmpeg.write_frames(str(out), (W, H), fps=FPS, quality=7, macro_block_size=16)
    writer.send(None)
    n = 0

    def put(img: Image.Image, repeat: int = 1) -> None:
        nonlocal n
        buf = np.asarray(img.convert("RGB")).tobytes()
        for _ in range(repeat):
            writer.send(buf)
            n += 1

    try:
        put(title, 5 * FPS)
        gate_scenes(args, detector, put)
        patrol_scene(args, detector, put)
        put(result, 8 * FPS)
        put(credits, 5 * FPS)
    finally:
        writer.close()
    print(f"wrote {out} ({n / FPS:.1f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
