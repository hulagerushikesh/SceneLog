"""The owner's counting page for the gate-log test (local only).

Serves a page that plays each test clip with its gate line drawn on top. The
owner presses In or Out (or the I and O keys) each time a vehicle crosses the
line. Every mark is saved at once to COUNT_DIR/<clip>.json, so closing the
page loses nothing. The builder does not open these files until the gate-log
settings are frozen.

Usage::

    $HOME/miniforge3/bin/python3 -I scripts/count_server.py VIDEO_DIR COUNT_DIR [--port 8766]

VIDEO_DIR holds browser-playable copies of the test clips (<clip>.mp4).
"""
from __future__ import annotations

import argparse
import json
import re
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLIP_RE = re.compile(r"^[0-9][0-9A-Za-z.\-]+\.G[0-9]{3}$")

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SceneLog gate count</title>
<style>
 body { margin:0; font:15px/1.45 -apple-system, BlinkMacSystemFont, sans-serif; color:#1d2327; background:#f6f8f9; }
 main { max-width:1320px; margin:0 auto; padding:16px 20px 40px; }
 h1 { font-size:20px; margin:0 0 4px; }
 .help { color:#5f6b73; margin:0 0 12px; max-width:90ch; }
 .row { display:flex; gap:16px; align-items:flex-start; flex-wrap:wrap; }
 .stage { position:relative; width:960px; max-width:100%; }
 video { width:100%; display:block; border-radius:8px; }
 canvas { position:absolute; left:0; top:0; pointer-events:none; }
 .side { flex:1 1 280px; min-width:260px; }
 select, button { font:inherit; }
 select { padding:6px 8px; border-radius:6px; border:1px solid #c3ccd2; width:100%; }
 .big { display:flex; gap:10px; margin:12px 0; }
 .big button { flex:1; padding:14px 0; font-size:18px; font-weight:600; border:0; border-radius:10px; cursor:pointer; color:#fff; }
 .in { background:#1f7a4d; } .out { background:#2f5f9e; }
 .speed button { padding:4px 10px; border:1px solid #c3ccd2; background:#fff; border-radius:6px; cursor:pointer; }
 .speed button.on { background:#1d2327; color:#fff; }
 ol { padding-left:22px; max-height:330px; overflow:auto; background:#fff; border:1px solid #dde3e7; border-radius:8px; padding:8px 8px 8px 30px; }
 li { margin:2px 0; } li button { margin-left:8px; font-size:12px; }
 .status { color:#5f6b73; font-size:13px; }
 .done { margin-top:10px; }
</style></head><body><main>
<h1>Gate count</h1>
<p class="help">Watch each clip. Every time a <b>vehicle</b> (car, van, truck, bus) drives across the
<b style="color:#d22">red line</b>, press <b>In</b> if it moves towards the green <b>IN</b> dot, otherwise
<b>Out</b>. Press when the <b>middle of the vehicle</b> is on the line (pause and step back if needed;
the time is what you see in the player). Keys: <b>I</b> = In, <b>O</b> = Out, <b>Space</b> = pause, <b>&larr;</b> = back 5 s.
Count every vehicle, even parked ones that pull out. Ignore people and bicycles. If you are unsure,
pause and step back. Each press is saved at once.</p>
<div class="row">
 <div class="stage"><video id="v" controls muted playsinline></video><canvas id="c"></canvas></div>
 <div class="side">
  <label>Clip <select id="clip"></select></label>
  <div class="big"><button class="in" id="bin">In (I)</button><button class="out" id="bout">Out (O)</button></div>
  <div class="speed">Speed: <button data-s="0.5">0.5&times;</button> <button data-s="1" class="on">1&times;</button>
   <button data-s="2">2&times;</button></div>
  <h3>Marks in this clip</h3><ol id="marks"></ol>
  <label class="done"><input type="checkbox" id="done"> I have watched this whole clip</label>
  <p class="status" id="status"></p>
 </div>
</div>
</main>
<script>
const GATES = __GATES__, CLIPS = __CLIPS__;
const v = document.getElementById("v"), c = document.getElementById("c"), sel = document.getElementById("clip");
const list = document.getElementById("marks"), status = document.getElementById("status"), done = document.getElementById("done");
let clip = null, data = {marks: [], finished: false};
for (const k of CLIPS) { const o = document.createElement("option"); o.value = k; o.textContent = k; sel.appendChild(o); }
function cam(k) { return k.slice(-4); }
function draw() {
  // size the drawing to the video picture itself (a canvas left to size itself
  // defaults to 150 px tall, which squashed the line towards the top)
  const g = GATES[cam(clip)], w = v.clientWidth, h = v.clientHeight, x = c.getContext("2d");
  c.width = w; c.height = h; c.style.width = w + "px"; c.style.height = h + "px";
  const sx = w / 1920, sy = h / 1080; x.clearRect(0, 0, w, h);
  x.strokeStyle = "#e22"; x.lineWidth = 4; x.beginPath();
  x.moveTo(g.line[0][0] * sx, g.line[0][1] * sy); x.lineTo(g.line[1][0] * sx, g.line[1][1] * sy); x.stroke();
  x.fillStyle = "#1c3"; x.beginPath(); x.arc(g.in_point[0] * sx, g.in_point[1] * sy, 8, 0, 7); x.fill();
  x.font = "bold 16px sans-serif"; x.fillText("IN", g.in_point[0] * sx + 12, g.in_point[1] * sy + 5);
}
function fmt(t) { const m = Math.floor(t / 60), s = (t % 60).toFixed(1); return m + ":" + (s < 10 ? "0" : "") + s; }
function show() {
  list.innerHTML = "";
  data.marks.forEach((m, i) => {
    const li = document.createElement("li");
    li.textContent = fmt(m.t) + "  " + (m.dir === "in" ? "In" : "Out");
    const b = document.createElement("button"); b.textContent = "remove";
    b.onclick = () => { data.marks.splice(i, 1); save(); };
    const g = document.createElement("button"); g.textContent = "go to";
    g.onclick = () => { v.currentTime = Math.max(0, m.t - 3); };
    li.append(g, b); list.appendChild(li);
  });
  done.checked = !!data.finished;
}
async function save() {
  data.marks.sort((a, b) => a.t - b.t); show();
  const r = await fetch("/save/" + clip, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)});
  status.textContent = r.ok ? "Saved (" + data.marks.length + " marks)" : "Not saved! Tell Claude.";
}
async function load(k) {
  clip = k; v.src = "/video/" + k + ".mp4";
  const r = await fetch("/load/" + k); data = r.ok ? await r.json() : {marks: [], finished: false};
  show(); status.textContent = data.marks.length + " marks so far";
}
function mark(dir) { if (!clip) return; data.marks.push({t: +v.currentTime.toFixed(2), dir}); save(); }
document.getElementById("bin").onclick = () => mark("in");
document.getElementById("bout").onclick = () => mark("out");
done.onchange = () => { data.finished = done.checked; save(); };
sel.onchange = () => load(sel.value);
document.querySelectorAll(".speed button").forEach(b => b.onclick = () => {
  v.playbackRate = +b.dataset.s; document.querySelectorAll(".speed button").forEach(x => x.classList.remove("on")); b.classList.add("on"); });
v.addEventListener("loadedmetadata", draw); window.addEventListener("resize", draw);
new ResizeObserver(draw).observe(v);
v.addEventListener("ratechange", () => {});
document.addEventListener("keydown", e => {
  if (e.target.tagName === "SELECT") return;
  if (e.key === "i" || e.key === "I") { mark("in"); e.preventDefault(); }
  else if (e.key === "o" || e.key === "O") { mark("out"); e.preventDefault(); }
  else if (e.key === " ") { v.paused ? v.play() : v.pause(); e.preventDefault(); }
  else if (e.key === "ArrowLeft") { v.currentTime = Math.max(0, v.currentTime - 5); e.preventDefault(); }
});
load(CLIPS[0]);
</script></body></html>
"""


def make_handler(video_dir: Path, count_dir: Path, page: bytes):
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args):  # keep the terminal quiet
            pass

        def _clip(self, prefix: str) -> str | None:
            name = self.path[len(prefix):].removesuffix(".mp4")
            return name if CLIP_RE.match(name) else None

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._send(200, page, "text/html; charset=utf-8")
            elif self.path.startswith("/video/") and (clip := self._clip("/video/")):
                f = video_dir / f"{clip}.mp4"
                if not f.exists():
                    return self._send(404, b"no such clip", "text/plain")
                return self._send_video(f)
            elif self.path.startswith("/load/") and (clip := self._clip("/load/")):
                f = count_dir / f"{clip}.json"
                if f.exists():
                    self._send(200, f.read_bytes(), "application/json")
                else:
                    self._send(404, b"{}", "application/json")
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self):
            clip = self._clip("/save/") if self.path.startswith("/save/") else None
            if not clip:
                return self._send(404, b"not found", "text/plain")
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            marks = [{"t": float(m["t"]), "dir": "in" if m.get("dir") == "in" else "out"}
                     for m in body.get("marks", [])]
            out = {"clip": clip, "marks": sorted(marks, key=lambda m: m["t"]),
                   "finished": bool(body.get("finished"))}
            (count_dir / f"{clip}.json").write_text(json.dumps(out, indent=1) + "\n")
            self._send(200, b"ok", "text/plain")

        def _send_video(self, f: Path):
            """Serve the file with byte-range support, so the player can seek."""
            size = f.stat().st_size
            start, end = 0, size - 1
            m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
            if m:
                if m.group(1):
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                else:
                    start = max(0, size - int(m.group(2)))
                end = min(end, size - 1)
            self.send_response(206 if m else 200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            if m:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            with open(f, "rb") as fh:
                fh.seek(start)
                left = end - start + 1
                try:
                    while left > 0:
                        chunk = fh.read(min(1 << 20, left))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        def _send(self, code: int, body: bytes, kind: str):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(video_dir), **kw)

    return Handler


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video_dir")
    ap.add_argument("count_dir")
    ap.add_argument("--port", type=int, default=8766)
    args = ap.parse_args()
    video_dir, count_dir = Path(args.video_dir), Path(args.count_dir)
    count_dir.mkdir(parents=True, exist_ok=True)
    gates = json.loads((ROOT / "selection/gates.json").read_text())
    gates = {k: v for k, v in gates.items() if not k.startswith("_")}
    clips = sorted(p.stem for p in video_dir.glob("*.mp4"))
    page = PAGE.replace("__GATES__", json.dumps(gates)).replace("__CLIPS__", json.dumps(clips)).encode()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(video_dir, count_dir, page))
    print(f"counting page on http://127.0.0.1:{args.port}/ ({len(clips)} clips)", flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
