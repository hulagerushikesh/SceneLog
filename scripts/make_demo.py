"""Make the 60-second demo video from the test run, with people's heads blurred.

Layout: a 6-second title card, five 8-second event scenes, a 9-second result
card and a 5-second credits card (60 s, 1280x720, 10 frames per second).

The five scenes are picked by a fixed rule, so they show the result honestly
rather than the best moments: the first alert (in clip order) of each of
these kinds --
  1. real, model kept it         2. real, model kept it (another event type)
  3. real, model rejected it     4. false, model kept it
  5. false, model removed it

Each scene is zoomed to a 16:9 window around the event (at least 800 source
pixels wide). Every frame is blurred before it is cropped or drawn on: heads of the saved
person tracks and of a fresh tiled person search on that frame
(``scenelog.redact``). Text in the scenes is only the event type, the time,
the model's verdict and whether a human label agrees.

Usage (isolated, it reads downloaded video and labels)::

    .venv/bin/python -I scripts/make_demo.py --runs runs/test_full --tracks runs/test_rules \
        --videos DIR --labels LABEL_DIR BOX_DIR --detector yolox_s.onnx \
        --result runs/test_pass_line.json --out outputs/demo/scenelog_demo.mp4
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
sys.path.insert(0, str(ROOT / "scripts"))

from compare_variants import candidates, label_file  # noqa: E402
from scenelog import EVENT_TYPES, EVENT_WORDS  # noqa: E402
from scenelog.matching import from_meva, match  # noqa: E402
from scenelog.privacy import blur_heads  # noqa: E402
from scenelog.redact import person_boxes  # noqa: E402
from scenelog.tracking import TrackingResult, make_detector  # noqa: E402

W, H, FPS = 1280, 720, 10
SCENE_S, HALF = 8.0, 4.0
SRC = (1920, 1080)
FONT = "/System/Library/Fonts/HelveticaNeue.ttc"
INK, MUTED, BG = (245, 247, 248), (170, 180, 186), (22, 27, 31)
GOOD, BAD = (88, 196, 132), (236, 120, 110)


def font(size: int, bold: bool = False):
    try:
        return ImageFont.truetype(FONT, size, index=1 if bold else 0)
    except OSError:
        return ImageFont.load_default()


def card(lines: list[tuple[str, int, bool, tuple]]) -> Image.Image:
    """A dark card with centred lines: (text, size, bold, colour)."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    fonts = [font(s, b) for _, s, b, _ in lines]
    heights = [f.getbbox("Ag")[3] + s // 2 for f, (_, s, _, _) in zip(fonts, lines)]
    y = (H - sum(heights)) // 2
    for (text, _, _, col), f, h in zip(lines, fonts, heights):
        w = d.textlength(text, font=f)
        d.text(((W - w) / 2, y), text, font=f, fill=col)
        y += h
    return img


def pick(scenes: list[dict]) -> list[dict]:
    want = [("real", True, None), ("real", True, "other"), ("real", False, None),
            ("false", True, None), ("false", False, None)]
    chosen = []
    for real_word, kept, other in want:
        for s in scenes:
            if s in chosen or (s["real"] != (real_word == "real")) or s["kept"] != kept:
                continue
            if other and any(c["kind"] == s["kind"] for c in chosen if c["real"] and c["kept"]):
                continue
            chosen.append(s)
            break
    return chosen


def window(box, min_w: float = 800.0, aspect: float = 16 / 9):
    """A 16:9 window around the event, at least ``min_w`` source pixels wide."""
    x1, y1, x2, y2 = box
    w = min(max(min_w, 3 * (x2 - x1), 3 * (y2 - y1) * aspect), SRC[0])
    h = w / aspect
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    left = min(max(0.0, cx - w / 2), SRC[0] - w)
    top = min(max(0.0, cy - h / 2), SRC[1] - h)
    return left, top, left + w, top + h


def scene_frames(s: dict, detector) -> list[Image.Image]:
    import imageio_ffmpeg

    start = max(0.0, s["time_s"] - HALF)
    gen = imageio_ffmpeg.read_frames(
        s["video"], input_params=["-ss", f"{start:.3f}"],
        output_params=["-t", f"{SCENE_S}", "-vf", f"fps={FPS}"])
    next(gen)
    out = []
    box = list(s["vehicle_box"])
    if s.get("person_box"):
        pb = s["person_box"]
        box = [min(box[0], pb[0]), min(box[1], pb[1]), max(box[2], pb[2]), max(box[3], pb[3])]
    wx1, wy1, wx2, wy2 = window(box)
    sx, sy = W / (wx2 - wx1), H / (wy2 - wy1)
    caption = (f"{s['day']} {s['clock']}  ·  camera {s['camera']}  ·  "
               f"rules: {EVENT_WORDS[s['kind']]}")
    verdict = ("Model: YES, keep" if s["kept"] else "Model: NO, remove")
    truth = ("Human label: real event" if s["real"] else "Human label: no such event")
    right = s["kept"] == s["real"]
    try:
        for k, buf in enumerate(gen):
            if k >= int(SCENE_S * FPS):
                break
            frame = np.frombuffer(buf, dtype=np.uint8).reshape(SRC[1], SRC[0], 3)
            t = start + k / FPS
            img = blur_heads(Image.fromarray(frame), person_boxes(frame, t, s["tracks"], detector))
            img = img.crop((int(wx1), int(wy1), int(wx2), int(wy2))).resize((W, H), Image.BICUBIC)
            d = ImageDraw.Draw(img)
            x1, y1, x2, y2 = s["vehicle_box"]
            d.rectangle(((x1 - wx1) * sx - 6, (y1 - wy1) * sy - 6, (x2 - wx1) * sx + 6, (y2 - wy1) * sy + 6),
                        outline=(255, 214, 10), width=3)
            d.rectangle((0, H - 96, W, H), fill=(0, 0, 0))
            d.text((24, H - 86), caption, font=font(26, True), fill=INK)
            d.text((24, H - 46), verdict, font=font(24), fill=INK)
            d.text((330, H - 46), truth, font=font(24), fill=MUTED)
            tag = "model right" if right else "model wrong"
            f = font(24, True)
            d.text((W - 24 - d.textlength(tag, font=f), H - 46), tag, font=f, fill=GOOD if right else BAD)
            out.append(img)
    finally:
        gen.close()
    while len(out) < int(SCENE_S * FPS):  # clip ended early: hold the last frame
        out.append(out[-1])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True)
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--videos", required=True)
    ap.add_argument("--labels", nargs="+", required=True)
    ap.add_argument("--detector", required=True)
    ap.add_argument("--result", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    roots = [Path(p) for p in args.labels]
    sel = json.loads((ROOT / "selection/clips.json").read_text())["test"]

    scenes = []
    for entry in sel:
        clip = entry["clip"]
        events = json.loads((Path(args.runs) / clip / "events.json").read_text())["events"]
        if not events:
            continue
        labs = from_meva(label_file(roots, clip, "activities"), label_file(roots, clip, "types"),
                         label_file(roots, clip, "geom"), 30.0, set(EVENT_TYPES))
        pairs = match(candidates(events), labs)
        for i, e in enumerate(events):
            if e["time_s"] < HALF or e["time_s"] > 296 - HALF:
                continue
            scenes.append({"clip": clip, "camera": entry["camera"], "day": clip[:10], "clock": e["clock"],
                           "time_s": e["time_s"], "kind": e["kind"], "kept": e["vlm_verdict"] is not False,
                           "real": i in pairs, "vehicle_box": e["vehicle_box"],
                           "person_box": e["person_box"]})
    chosen = pick(scenes)
    detector = make_detector(args.detector, conf_threshold=0.1)
    for s in chosen:
        s["video"] = str(next(Path(args.videos).glob(f"{s['clip']}*.avi")))
        s["tracks"] = TrackingResult.load(Path(args.tracks) / s["clip"] / "tracks.npz").tracks
        print("scene:", s["clip"], s["clock"], s["kind"], "kept" if s["kept"] else "removed",
              "real" if s["real"] else "false", flush=True)

    r = json.loads(Path(args.result).read_text())["variants"]["D"]
    title = card([
        ("SceneLog", 64, True, INK),
        ("Fixed-camera video in, plain-language events out,", 30, False, INK),
        ("on an 8 GB MacBook Air with no cloud.", 30, False, INK),
        ("", 20, False, INK),
        ("Question: does a small vision-language model check", 28, False, MUTED),
        ("cut false alerts without losing real events?", 28, False, MUTED),
    ])
    result = card([
        ("Test result (1 hour, 3 unseen cameras): fail", 40, True, INK),
        ("", 16, False, INK),
        (f"Real alerts kept: {r['real_kept']} of {r['real']} ({r['real_kept_share']:.0%})   needed 80%",
         30, False, BAD),
        (f"False alerts removed: {r['false_removed']} of {r['false']} ({r['false_removed_share']:.0%})"
         "   needed 50%", 30, False, BAD),
        ("", 16, False, INK),
        ("The pass line was written down before the test video was opened.", 26, False, MUTED),
        ("A 2B model on cropped frames was not a reliable second opinion here.", 26, False, MUTED),
    ])
    credits = card([
        ("Video: MEVA dataset, Kitware Inc. and IARPA, CC BY 4.0", 28, False, INK),
        ("People's heads are blurred in every frame.", 28, False, INK),
        ("Detector YOLOX-S · tracker VisionTrack · model Qwen3-VL 2B (llama.cpp)", 24, False, MUTED),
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
        put(title, 6 * FPS)
        for s in chosen:
            for img in scene_frames(s, detector):
                put(img)
        put(result, 9 * FPS)
        put(credits, 5 * FPS)
    finally:
        writer.close()
    print(f"wrote {out} ({n / FPS:.1f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
