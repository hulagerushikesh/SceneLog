"""Build the searchable timeline page for one side's checked event lists.

One self-contained folder: ``index.html`` plus a ``thumbs/`` folder. Each
event gets a thumbnail cut around the vehicle (and person) at the event time,
with every person's head blurred first (``scenelog.redact``), a wall-clock
time, the camera, and the model's sentence. The page searches as you type
("van stop", "got into") and can show or hide the alerts the model rejected.
Each card also says whether the alert matched a human label, so the page is
honest about what is right and what is not.

Usage (isolated, it reads downloaded video and labels)::

    .venv/bin/python -I scripts/build_timeline.py test --runs runs/test_full \
        --tracks runs/test_rules --videos DIR --labels LABEL_DIR BOX_DIR \
        --detector yolox_s.onnx --out outputs/timeline
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from compare_variants import candidates, label_file  # noqa: E402
from scenelog import EVENT_TYPES, EVENT_WORDS  # noqa: E402
from scenelog.crops import crop_box, frame_at, shrink  # noqa: E402
from scenelog.matching import from_meva, match  # noqa: E402
from scenelog.privacy import blur_heads  # noqa: E402
from scenelog.redact import person_boxes  # noqa: E402
from scenelog.tracking import TrackingResult, make_detector  # noqa: E402

THUMB_SIDE = 480
MIN_W, ASPECT = 640, 1.6  # thumbnails show at least 640 source pixels across, 16:10


def context_box(box, frame_wh):
    """Grow ``box`` to a 16:10 window at least MIN_W wide, kept inside the frame."""
    x1, y1, x2, y2 = box
    fw, fh = frame_wh
    w = max(MIN_W, x2 - x1, (y2 - y1) * ASPECT)
    w = min(w, fw, fh * ASPECT)
    h = w / ASPECT
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    left = min(max(0, cx - w / 2), fw - w)
    top = min(max(0, cy - h / 2), fh - h)
    return int(left), int(top), int(left + w), int(top + h)

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SceneLog timeline</title>
<style>
  :root { --ink:#1d2327; --muted:#5f6b73; --line:#dde3e7; --bg:#f6f8f9; --card:#fff;
          --ok:#1f7a4d; --okbg:#e5f4ec; --no:#9b2c2c; --nobg:#fbeaea; --warn:#8a5a00; --warnbg:#fdf3dc; }
  * { box-sizing: border-box; }
  body { margin:0; font:15px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
         color:var(--ink); background:var(--bg); }
  header { padding:24px 24px 8px; max-width:1100px; margin:0 auto; }
  h1 { margin:0 0 4px; font-size:22px; }
  .lede { margin:0; color:var(--muted); max-width:70ch; }
  .controls { position:sticky; top:0; background:var(--bg); padding:12px 24px; z-index:1;
              border-bottom:1px solid var(--line); }
  .controls-inner { max-width:1100px; margin:0 auto; display:flex; gap:16px; align-items:center; flex-wrap:wrap; }
  input[type=search] { flex:1 1 320px; font:inherit; padding:9px 12px; border:1px solid #c3ccd2;
                       border-radius:8px; background:#fff; }
  input[type=search]:focus { outline:2px solid #3b82c4; outline-offset:1px; }
  label { color:var(--muted); display:flex; gap:6px; align-items:center; }
  #count { color:var(--muted); margin-left:auto; }
  main { max-width:1100px; margin:0 auto; padding:16px 24px 48px; }
  h2 { font-size:15px; color:var(--muted); font-weight:600; margin:24px 0 8px; }
  .list { display:grid; grid-template-columns:repeat(auto-fill, minmax(320px, 1fr)); gap:14px; }
  article { background:var(--card); border:1px solid var(--line); border-radius:10px; overflow:hidden;
            display:flex; flex-direction:column; }
  article img { width:100%; aspect-ratio:16/10; object-fit:cover; background:#e9edf0; display:block; }
  .body { padding:10px 12px 12px; }
  .when { font-weight:600; font-variant-numeric:tabular-nums; }
  .what { margin:2px 0 8px; display:-webkit-box; -webkit-line-clamp:4; -webkit-box-orient:vertical; overflow:hidden; }
  .what.open { display:block; }
  .what { cursor:pointer; }
  .badges { display:flex; gap:6px; flex-wrap:wrap; }
  .badge { font-size:12px; padding:2px 8px; border-radius:999px; }
  .kept { background:var(--okbg); color:var(--ok); }
  .rejected { background:var(--nobg); color:var(--no); }
  .real { background:var(--okbg); color:var(--ok); }
  .false { background:var(--warnbg); color:var(--warn); }
  .empty { color:var(--muted); padding:24px 0; }
  footer { max-width:1100px; margin:0 auto; padding:0 24px 32px; color:var(--muted); font-size:13px; }
</style>
</head>
<body>
<header>
  <h1>SceneLog timeline</h1>
  <p class="lede">__LEDE__</p>
</header>
<div class="controls"><div class="controls-inner">
  <input id="q" type="search" placeholder="Search, e.g. &ldquo;white van stop&rdquo; or &ldquo;got into&rdquo;" aria-label="Search events" autofocus>
  <label><input id="rej" type="checkbox"> Show alerts the model rejected</label>
  <span id="count" aria-live="polite"></span>
</div></div>
<main id="out"></main>
<footer>__FOOTER__</footer>
<script>
const EVENTS = __DATA__;
const STOP = new Set("a an the did when where was were is are of in on at to by and or any what who".split(" "));
const stem = w => w.replace(/(ing|ed|es|s)$/, "");
const words = s => s.toLowerCase().match(/[a-z0-9]+/g) || [];
for (const e of EVENTS) e.terms = words(e.text).map(stem);
const q = document.getElementById("q"), rej = document.getElementById("rej");
const out = document.getElementById("out"), count = document.getElementById("count");
function esc(s) { const d = document.createElement("div"); d.textContent = s; return d.innerHTML; }
function render() {
  const want = words(q.value).filter(w => !STOP.has(w)).map(stem);
  const shown = EVENTS.filter(e => (rej.checked || e.kept) &&
    want.every(w => e.terms.some(t => t.startsWith(w) || w.startsWith(t) && t.length > 2)));
  count.textContent = shown.length + " of " + EVENTS.filter(e => rej.checked || e.kept).length + " events";
  if (!shown.length) { out.innerHTML = '<p class="empty">No events match.</p>'; return; }
  let html = "", cam = null;
  for (const e of shown) {
    if (e.camera !== cam) { cam = e.camera; html += '<h2>Camera ' + esc(cam) + '</h2><div class="list">'; }
    html += '<article><img loading="lazy" src="' + e.thumb + '" alt="' + esc(e.alt) + '"><div class="body">' +
      '<div class="when">' + esc(e.day + " " + e.clock) + '</div><p class="what" title="Click to show all">' + esc(e.sentence) + '</p>' +
      '<div class="badges"><span class="badge ' + (e.kept ? 'kept">Model kept' : 'rejected">Model rejected') + '</span>' +
      '<span class="badge ' + (e.real ? 'real">Matches a human label' : 'false">No matching label') + '</span></div>' +
      '</div></article>';
    const next = shown[shown.indexOf(e) + 1];
    if (!next || next.camera !== cam) html += "</div>";
  }
  out.innerHTML = html;
  for (const p of out.querySelectorAll(".what")) p.addEventListener("click", () => p.classList.toggle("open"));
}
q.addEventListener("input", render); rej.addEventListener("change", render); render();
</script>
</body>
</html>
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("side", choices=["dev", "test"])
    ap.add_argument("--runs", required=True)
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--videos", required=True)
    ap.add_argument("--labels", nargs="+", required=True)
    ap.add_argument("--detector", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    roots = [Path(p) for p in args.labels]
    out = Path(args.out)
    (out / "thumbs").mkdir(parents=True, exist_ok=True)
    detector = make_detector(args.detector, conf_threshold=0.1)
    sel = json.loads((ROOT / "selection/clips.json").read_text())[args.side]

    data = []
    for entry in sel:
        clip = entry["clip"]
        events = json.loads((Path(args.runs) / clip / "events.json").read_text())["events"]
        if not events:
            continue
        tracks = TrackingResult.load(Path(args.tracks) / clip / "tracks.npz").tracks
        labs = from_meva(label_file(roots, clip, "activities"), label_file(roots, clip, "types"),
                         label_file(roots, clip, "geom"), 30.0, set(EVENT_TYPES))
        pairs = match(candidates(events), labs)
        video = str(next(Path(args.videos).glob(f"{clip}*.avi")))
        wh = (1920, 1080)
        for i, e in enumerate(events):
            frame = frame_at(video, e["time_s"], wh)
            img = blur_heads(Image.fromarray(frame), person_boxes(frame, e["time_s"], tracks, detector))
            pbox = tuple(e["person_box"]) if e["person_box"] else None
            x1, y1, x2, y2 = context_box(crop_box(tuple(e["vehicle_box"]), wh, pbox, margin=0.5), wh)
            name = f"{clip}_{i:03d}.jpg"
            shrink(img.crop((x1, y1, x2, y2)), THUMB_SIDE).save(out / "thumbs" / name, quality=85)
            kept = e["vlm_verdict"] is not False
            desc = (e.get("vlm_description") or "").strip()
            sentence = EVENT_WORDS[e["kind"]].capitalize() + "." + (f" Model: {desc}" if desc else "")
            data.append({
                "camera": entry["camera"], "day": clip[:10], "clock": e["clock"], "t": e["time_s"],
                "sentence": sentence, "kept": kept, "real": i in pairs, "thumb": f"thumbs/{name}",
                "alt": f"{EVENT_WORDS[e['kind']]} at {e['clock']}, camera {entry['camera']}",
                "text": f"{EVENT_WORDS[e['kind']]} {desc} {entry['camera']} {e['clock']} {clip[:10]}",
            })
        print(f"{clip}: {len(events)} events", flush=True)

    data.sort(key=lambda d: (d["camera"], d["day"], d["clock"]))
    kept = sum(d["kept"] for d in data)
    lede = (f"{len(data)} alerts from the track rules on 1 hour of test video (3 cameras); the "
            f"vision-language model kept {kept}. Badges show whether each alert matches a human "
            "label. On this test the model check failed its pass line, so treat its verdicts with care.")
    footer = ("Video: MEVA dataset by Kitware Inc. and IARPA, CC BY 4.0. People's heads are blurred "
              "in every thumbnail. Built by SceneLog on a MacBook Air, with no cloud services.")
    page = (PAGE.replace("__DATA__", json.dumps(data).replace("</", "<\\/"))
            .replace("__LEDE__", html.escape(lede)).replace("__FOOTER__", html.escape(footer)))
    (out / "index.html").write_text(page)
    print(f"wrote {len(data)} events to {out / 'index.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
