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


# Line settings that differ by what is being looked for (tuned on G336 15:15-15:20,
# planning/GENERIC.md). People walk side by side (so two people close together are
# two crossings), and are often hidden right at the line, so a person first seen
# just past the line walking away from it counts as crossing.
KIND_LINE_SETTINGS = {
    "vehicle": {},
    "person": {"dedupe_px": 40.0, "edge_px": 70.0, "edge_move_px": 5.0},
}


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
            kind_of = {t.track_id: t.kind for t in tracks}
            found = []
            for kind in kinds:  # each kind with its own settings
                cfg = replace(gate_cfg or GateConfig(), kinds=(kind,), **KIND_LINE_SETTINGS[kind])
                found += gate_log(tracks, gate, cfg, paused)
            for c in sorted(found, key=lambda c: c.time_s):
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
                            "track_ids": list(s.track_ids), "box": [round(v, 1) for v in s.box],
                            "end_box": [round(v, 1) for v in s.end_box],
                            "start_move": round(s.start_move, 1), "end_move": round(s.end_move, 1)})
    out.sort(key=lambda e: e["time_s"])
    return out


def join_clips(clip_events: list[tuple[float, float, list[dict]]], max_gap_s: float = 2.0,
               max_jump_px: float = 150.0) -> list[dict]:
    """Put the events of back-to-back clips on one clock and join stays cut by a
    clip boundary. ``clip_events``: (clip start, clip end, events) with times in
    seconds since midnight; events have ``time_s`` relative to their clip.
    Returns events with ``s`` (and ``start_s`` / ``end_s`` for stays) on that clock."""
    out: list[dict] = []
    open_stays: list[dict] = []  # stays still inside when their clip ended
    for c0, c1, events in sorted(clip_events, key=lambda x: x[0]):
        carried, open_next = [], []
        for e in sorted(events, key=lambda e: e["time_s"]):
            e = dict(e, s=round(c0 + e["time_s"], 2))
            if e["event"] == "stay":
                e["start_s"], e["end_s"] = round(c0 + e["start"], 2), round(c0 + e["end"], 2)
                prev = None
                if not e["entered"] and e["start"] <= max_gap_s:
                    cands = [p for p in open_stays if p["place"] == e["place"] and p["kind"] == e["kind"]
                             and -1.5 <= c0 - p["end_s"] <= max_gap_s + 0.5  # clips can overlap by a moment
                             and _jump(p["end_box"], e["box"]) <= max_jump_px and p not in carried]
                    prev = min(cands, key=lambda p: _jump(p["end_box"], e["box"])) if cands else None
                if prev:
                    prev.update(end_s=e["end_s"], end_box=e["end_box"], left=e["left"], end_move=e.get("end_move"),
                                duration=round(e["end_s"] - prev["start_s"], 1),
                                track_ids=prev["track_ids"] + e["track_ids"])
                    carried.append(prev)
                    e = prev
                else:
                    out.append(e)
                if not e["left"] and c1 - e["end_s"] <= max_gap_s:
                    open_next.append(e)
            else:
                out.append(e)
        open_stays = open_next
    out.sort(key=lambda e: e["s"])
    return out


def _jump(a, b) -> float:
    return float(((a[0] + a[2]) / 2 - (b[0] + b[2]) / 2) ** 2 + (a[3] - b[3]) ** 2) ** 0.5


def visits(events: list[dict], block_start_s: float, block_end_s: float, min_s: float = 60.0,
           same_spot_px: float = 40.0, same_spot_gap_s: float = 600.0, edge_s: float = 15.0,
           frame_w: float = 1920.0, drove_px: float = 100.0, seen_move: float | None = None,
           frame_h: float = 1080.0) -> list[dict]:
    """Turn joined area stays (from ``join_clips``) into visits for a log of
    arrivals and departures (planning/LOADING_BAY.md).

    A parked vehicle's track can drop out for a while (hidden, or cut by the
    frame edge) and come back in the same spot; such stays are one visit when
    the new one starts within ``same_spot_gap_s`` where the old one ended.
    A visit "arrived" if it started after the video began and "left" if it
    ended before the video ended; otherwise that time is unknown. Vehicles can
    come in at the frame edge inside the area, so crossing the area's outline
    is not needed. Visits shorter than ``min_s`` are dropped.

    A stay whose last piece drove more than ``drove_px`` and ended partly out
    of the frame (wider than ``frame_w``) has left; nothing is joined onto it,
    so a car passing later at the frame edge is not taken for its return.

    With ``seen_move``, an arrival or departure time is only given when it was
    seen happening: the vehicle moved at least ``seen_move`` times its box
    height in its first seconds (for a departure: its last seconds, and it went
    out of the area or the frame, or drove at least its own height). A
    vehicle that just appears standing still was missed arriving (hidden, cut
    by the frame edge, or not yet detected); it gets ``arrival_not_seen`` and
    no arrival time. One that vanishes standing still inside the picture
    (hidden by a passing car, say) gets ``departure_not_seen``. A made-up time
    is worse than "not seen"."""
    stays = sorted((dict(e) for e in events if e["event"] == "stay"), key=lambda e: e["start_s"])
    out: list[dict] = []

    def drove_out(p: dict) -> bool:
        b = p["end_box"]
        return (b[0] < 0 or b[2] > frame_w) and _jump(p["seg_box"], b) > drove_px

    for s in stays:
        s["seg_box"] = s["box"]
        prev = None
        for p in out:
            gap = s["start_s"] - p["end_s"]
            if p["place"] == s["place"] and p["kind"] == s["kind"] and 0 < gap <= same_spot_gap_s \
                    and not drove_out(p) \
                    and _jump(p["end_box"], s["box"]) <= same_spot_px and (prev is None or p["end_s"] > prev["end_s"]):
                prev = p
        if prev:
            prev.update(end_s=s["end_s"], end_box=s["end_box"], seg_box=s["box"], end_move=s.get("end_move"),
                        left=s.get("left"), track_ids=prev["track_ids"] + s["track_ids"])
        else:
            out.append(s)
    res = []
    for v in out:
        v.pop("seg_box")
        v["duration"] = round(v["end_s"] - v["start_s"], 1)
        v["arrived"] = v["start_s"] > block_start_s + edge_s
        v["departed"] = v["end_s"] < block_end_s - edge_s
        if seen_move is not None:
            def at_edge(b) -> bool:
                return b[0] <= 2 or b[1] <= 2 or b[2] >= frame_w - 2 or b[3] >= frame_h - 2

            def moved(move, b, share) -> bool:
                return move is None or move >= share * (b[3] - b[1])

            # Arriving: it moved in. Leaving: it moved and then went out of the
            # area or the frame, or drove at least its own height (a hidden car's
            # box shifts a little as it is covered, but not that far).
            came = moved(v.get("start_move"), v["box"], seen_move)
            went = moved(v.get("end_move"), v["end_box"], seen_move) and (
                v.get("left") or at_edge(v["end_box"]) or moved(v.get("end_move"), v["end_box"], 1.0))
            v["arrival_not_seen"] = v["arrived"] and not came
            v["departure_not_seen"] = v["departed"] and not went
            v["arrived"] = v["arrived"] and came
            v["departed"] = v["departed"] and went
        if v["duration"] >= min_s:
            res.append(v)
    return res
