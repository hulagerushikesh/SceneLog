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
import tempfile
from itertools import pairwise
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
    # An area's stays come in pieces when a vehicle is hidden for a while; a visit is the whole of it.
    # So "longer than 30 minutes" is asked of the visits wherever there is a visit log.
    if visits is not None:
        events = [e for e in events if e["event"] == "cross"] + [
            {"event": "stay", "place": v["place"], "s": v["start_s"], "start_s": v["start_s"], "end_s": v["end_s"],
             "duration": v["end_s"] - v["start_s"], "line": i} for i, v in enumerate(visits, len(out) - len(visits))]
    lines = list(out)
    for a in alerts(events, rules):
        src = events[a["index"]]
        home = lines[src["line"]] if "line" in src else next(
            (x for x in lines if x["place"] == src["place"] and x["start_s"] == src["s"]), None)
        if home is not None and all(b["rule"] != a["rule"] for b in home.setdefault("alerts", [])):
            home["alerts"].append({"rule": a["rule"], "name": a["name"], "s": a["s"]})
    return sorted(out, key=lambda x: x["start_s"])


def clip_span(clip: str) -> tuple[float, float]:
    """Start and end of a clip named by its times, in seconds since midnight."""
    c = Clip.parse(clip)
    end = dt.datetime.strptime(c.end, "%H-%M-%S")
    return clock_s(c.start_time.strftime("%H:%M:%S")), end.hour * 3600 + end.minute * 60 + end.second


def remember_live(store: Store, folder: Path, camera_id: int, scene: dict) -> int:
    """The day of a live camera up to now (``scripts/live_camera.py``); returns the number of lines.
    The camera's own drawing is left alone: it may have been drawn again meanwhile."""
    folder = Path(folder)
    log, src = (json.loads((folder / f).read_text()) for f in ("all_events.json", "sources.json"))
    vis = json.loads((folder / "visits.json").read_text())["visits"] if (folder / "visits.json").exists() else None
    rec = store.recording(camera_id, log["date"], src["start_s"], src["sources"][-1]["end_s"], src["sources"])
    return len(store.save_entries(rec, entries_from(log["events"], vis, scene.get("rules", []))))


def _find(clip: str, dirs: list, pattern: str) -> str | None:
    return next((str(p.resolve()) for d in dirs for p in sorted(Path(d).glob(pattern.format(clip)))), None)


def remember_run(store: Store, run: Path, scene: dict, camera: str | None = None,
                 videos: list = (), dets: list = (), sources: list[dict] | None = None) -> tuple[int, int]:
    """Save a run folder; returns (recording id, number of diary lines).

    ``videos`` and ``dets`` are folders with the clips' video and saved detections, so the
    app can show the moment (with heads blurred); without them a line has no picture.
    ``sources`` gives all of that directly when a clip's name does not hold its times
    (phone video): one {start_s, end_s, paused, video, dets} per clip."""
    run = Path(run)
    log = json.loads((run / "all_events.json").read_text())
    vis = json.loads((run / "visits.json").read_text())["visits"] if (run / "visits.json").exists() else None
    if sources:
        sources = [{"name": c} | s for c, s in zip(log["clips"], sources, strict=True)]
        return _save(store, log, vis, scene, camera, sources)
    sources = []
    for clip in log["clips"]:
        a, b = clip_span(clip)
        one = run / clip / "events.json"
        paused = json.loads(one.read_text()).get("paused", []) if one.exists() else []
        sources.append({"name": clip, "start_s": a, "end_s": b, "paused": paused,
                        "video": _find(clip, videos, "{}*.avi"), "dets": _find(clip, dets, "{}.npz")})
    return _save(store, log, vis, scene, camera, sources)


def _from(events: list[dict], ov: float) -> list[dict]:
    """A file's events without its first ``ov`` seconds, which the file before it shows as well, counted from there on."""
    out = []
    for e in events:
        e = dict(e, time_s=round(e["time_s"] - ov, 2))
        if "end" in e:
            e |= {"start": round(e["start"] - ov, 2), "end": round(e["end"] - ov, 2)}
        if e["event"] == "cross" and e["time_s"] < 0 or e["event"] == "stay" and e["end"] <= 0:
            continue  # written down with the file before
        if e["event"] == "stay" and e["start"] < 0:
            e |= {"time_s": 0.0, "start": 0.0, "duration": round(e["end"], 1), "entered": False}
        out.append(e)
    return out


def remember_files(store: Store, files: list[dict], date: str, scene: dict, camera: str) -> tuple[int, int]:
    """Save video files that follow each other as one recording, so a vehicle that stands from one
    into the next is one line. ``files``: in order, each {"source", "events"} as ``phone_run.py`` left them."""
    from .scene import write_log
    from .watch import not_seen_at_gaps

    per_clip: list[tuple] = []
    for f in files:
        a, b, events = f["source"]["start_s"], f["source"]["end_s"], f["events"]
        before = per_clip[-1][1] if per_clip else a
        per_clip.append((before, b, _from(events, before - a)) if a < before else (a, b, events))
    with tempfile.TemporaryDirectory() as out:
        out = Path(out)
        write_log(scene, "scene.json", date, [f["source"]["name"] for f in files], per_clip, out, tuple(scene.get("size", (1920, 1080))))
        if (out / "visits.json").exists():  # vehicles are only said to come or go when seen driving; people are asked about here
            v = json.loads((out / "visits.json").read_text())
            not_seen_at_gaps([x for x in v["visits"] if x["kind"] != "vehicle"], [(a[1], b[0]) for a, b in pairwise(per_clip)])
            (out / "visits.json").write_text(json.dumps(v))
        return remember_run(store, out, scene, camera, sources=[f["source"] for f in files])


def _save(store: Store, log: dict, vis, scene: dict, camera: str | None, sources: list[dict]) -> tuple[int, int]:
    cam = store.camera(camera or log["camera"], scene)
    rec = store.recording(cam, log["date"], sources[0]["start_s"], sources[-1]["end_s"], sources)
    return rec, len(store.save_entries(rec, entries_from(log["events"], vis, scene.get("rules", []))))
