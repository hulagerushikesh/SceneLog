"""Scenes: one settings file per camera that turns a job into setup, not code.

A scene names the camera, its places (lines and areas) and what to look for
at each, plus alert rules (planning/GENERIC.md). ``scene_events`` turns the
tracks of one clip into plain event records that the log, the search page
and the alerts all share:

* line:  {"event": "cross", "dir": "in" | "out", ...}
* area:  {"event": "stay", "start", "end", "duration", "entered", "left", ...}
"""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from .areas import Area, AreaConfig, area_stays
from .events import Track
from .gate import Gate, GateConfig, gate_log


def load_scene(path: str | Path) -> dict:
    scene = json.loads(Path(path).read_text())
    names = [p["name"] for p in scene["places"]]
    if len(set(names)) != len(names):
        raise ValueError("place names must be different")
    for p in scene["places"]:
        if p["type"] not in ("line", "area"):
            raise ValueError(f"unknown place type {p['type']!r}")
        if not set(p.get("look_for", ["vehicle"])) <= {"vehicle", "person"}:
            raise ValueError(f"look_for must be vehicle and/or person, got {p.get('look_for')}")
    for r in scene.get("rules", []):
        if r.get("place") and r["place"] not in names:
            raise ValueError(f"rule {r['id']} names an unknown place {r['place']!r}")
    return scene


def scene_events(scene: dict, tracks: list[Track], paused: list[tuple[float, float]] | None = None,
                 gate_cfg: GateConfig | None = None, area_cfg: AreaConfig | None = None) -> list[dict]:
    out = []
    for p in scene["places"]:
        kinds = tuple(p.get("look_for", ["vehicle"]))
        if p["type"] == "line":
            gate = Gate.from_json(scene["camera"], p)
            cfg = replace(gate_cfg or GateConfig(), kinds=kinds)
            kind_of = {t.track_id: t.kind for t in tracks}
            for c in gate_log(tracks, gate, cfg, paused):
                out.append({"place": p["name"], "type": "line", "event": "cross", "kind": kind_of[c.track_ids[0]],
                            "time_s": round(c.time_s, 2), "dir": c.direction,
                            "dir_word": p.get("in_word" if c.direction == "in" else "out_word", c.direction),
                            "track_ids": list(c.track_ids), "box": [round(v, 1) for v in c.box]})
        else:
            area = Area(p["name"], tuple(tuple(xy) for xy in p["polygon"]), kinds)
            for s in area_stays(tracks, area, area_cfg, paused):
                out.append({"place": p["name"], "type": "area", "event": "stay", "kind": s.kind,
                            "time_s": round(s.start, 2), "start": round(s.start, 2), "end": round(s.end, 2),
                            "duration": round(s.duration, 1), "entered": s.entered, "left": s.left,
                            "track_ids": list(s.track_ids), "box": [round(v, 1) for v in s.box]})
    out.sort(key=lambda e: e["time_s"])
    return out
