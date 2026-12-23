"""Put a finished run into the one memory file (``scenelog.store``).

A run folder holds what ``scene_run.py`` or ``phone_run.py`` wrote:
``all_events.json`` (every line crossing and area stay on one clock) and, for
scenes with an area, ``visits.json``. Diary lines are the crossings plus the
visits; an area without a visit log gives its stays. Alerts come from the
scene's own rules.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from .alerts import alerts, clock_s
from .meva import Clip
from .store import Store


def entries_from(events: list[dict], visits: list[dict] | None, rules: list[dict]) -> list[dict]:
    out = []
    for e in events:
        detail = {k: e[k] for k in ("box", "end_box", "clip", "dir_word", "colour") if k in e}
        if e["event"] == "cross":
            out.append({"place": e["place"], "kind": "crossing", "what": e["kind"], "direction": e["dir"],
                        "start_s": e["s"], "detail": detail | {"clip_s": e["time_s"]}})
        elif visits is None:
            out.append({"place": e["place"], "kind": "stay", "what": e["kind"], "start_s": e["start_s"],
                        "end_s": e["end_s"], "detail": detail | {"clip_s": e["time_s"]}})
    for v in visits or []:
        out.append({"place": v["place"], "kind": "visit", "what": v["kind"], "start_s": v["start_s"],
                    "end_s": v["end_s"], "arrival_seen": v["arrived"], "leaving_seen": v["departed"],
                    "detail": {k: v[k] for k in ("box", "end_box", "clip") if k in v} | {"clip_s": v["time_s"]}})
    for a in alerts(events, rules):
        src = events[a["index"]]
        home = next((x for x in out if x["place"] == src["place"] and (
            x["start_s"] == src["s"] if src["event"] == "cross" else
            x["kind"] != "crossing" and x["start_s"] <= a["s"] <= x["end_s"])), None)
        if home is not None and all(b["rule"] != a["rule"] for b in home.setdefault("alerts", [])):
            home["alerts"].append({"rule": a["rule"], "name": a["name"], "s": a["s"]})
    return sorted(out, key=lambda x: x["start_s"])


def clip_span(clip: str) -> tuple[float, float]:
    """Start and end of a clip named by its times, in seconds since midnight."""
    c = Clip.parse(clip)
    end = dt.datetime.strptime(c.end, "%H-%M-%S")
    return clock_s(c.start_time.strftime("%H:%M:%S")), end.hour * 3600 + end.minute * 60 + end.second


def _find(clip: str, dirs: list, pattern: str) -> str | None:
    return next((str(p.resolve()) for d in dirs for p in sorted(Path(d).glob(pattern.format(clip)))), None)


def remember_run(store: Store, run: Path, scene: dict, camera: str | None = None,
                 spans: list[tuple[float, float]] | None = None, videos: list = (), dets: list = ()) -> tuple[int, int]:
    """Save a run folder; returns (recording id, number of diary lines).

    ``spans`` gives each clip's start and end when its name does not hold them (phone video).
    ``videos`` and ``dets`` are folders with the clips' video and saved detections, so the
    app can show the moment (with heads blurred); without them a line has no picture."""
    run = Path(run)
    log = json.loads((run / "all_events.json").read_text())
    vis = json.loads((run / "visits.json").read_text())["visits"] if (run / "visits.json").exists() else None
    spans = spans or [clip_span(c) for c in log["clips"]]
    sources = []
    for clip, (a, b) in zip(log["clips"], spans, strict=True):
        one = run / clip / "events.json"
        paused = json.loads(one.read_text()).get("paused", []) if one.exists() else []
        sources.append({"name": clip, "start_s": a, "end_s": b, "paused": paused,
                        "video": _find(clip, videos, "{}*.avi"), "dets": _find(clip, dets, "{}.npz")})
    cam = store.camera(camera or log["camera"], scene)
    rec = store.recording(cam, log["date"], spans[0][0], spans[-1][1], sources)
    return rec, len(store.save_entries(rec, entries_from(log["events"], vis, scene.get("rules", []))))
