"""Scenes: one settings file per camera that turns a job into setup, not code.

A scene names the camera, its places (lines and areas) and what to look for
at each, plus alert rules (planning/GENERIC.md). ``scene_events`` turns the
tracks of one clip into plain event records that the log, the search page
and the alerts all share:

* line:  {"event": "cross", "dir": "in" | "out", ...}
* area:  {"event": "stay", "start", "end", "duration", "entered", "left", ...}

The arrivals and departures of vehicles in an area come from when they stood
still (``stand_events``, ``stand_visits``); those of people from their stays
(``visits``).
"""
from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from .areas import Area, AreaConfig, area_stays, foot
from .events import Track
from .gate import Gate, GateConfig, gate_log
from .stands import Spots, Stand, StandConfig, join, pieces
from .tracking import Detections, stand_tracker_config, track_detections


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


# In a diary a vehicle hidden for up to 10 minutes and back in the same spot is one visit, and a
# pause right at the end of the video is not written down early (live, it may drive on).
DIARY = StandConfig(hidden_s=600.0, edge_stand_s=5.0)
SHUFFLE_S = 10.0  # a vehicle that moves up and stands again this soon is still on the same visit
UNSEEN_S = 60.0  # seen neither coming nor going: a vehicle must have stood this long to be written down


def _vehicle_areas(scene: dict) -> list[Area]:
    return [Area(p["name"], tuple(tuple(xy) for xy in p["polygon"]), ("vehicle",)) for p in scene["places"]
            if p["type"] == "area" and "vehicle" in p.get("look_for", ["vehicle"])]


def stand_events(scene: dict, seen: Detections | list[Track], paused: list[tuple[float, float]] | None = None) -> list[dict]:
    """Where vehicles stood still in one clip, in pieces, for ``stand_visits``; none without an area for vehicles.

    ``seen``: everything the detector found, or vehicles already followed; those cannot be checked
    against their empty spot. What was seen while the camera was turned away (``paused``) is left out, and
    nothing is said to come or go right beside such a time: then the whole picture moves."""
    if not _vehicle_areas(scene):
        return []
    spots = None
    if isinstance(seen, Detections):
        tracks = track_detections(seen, stand_tracker_config())
        still = lambda t: ~np.any([(t >= a) & (t <= b) for a, b in paused or [(1.0, 0.0)]], axis=0)  # noqa: E731
        spots = Spots(Detections(seen.rows[still(seen.rows[:, 0])], seen.frame_times[still(seen.frame_times)]))
    else:
        tracks = seen
    if paused:
        cut = []
        for t in tracks:
            keep = ~np.any([(t.times >= a) & (t.times <= b) for a, b in paused], axis=0)
            if keep.any():
                cut.append(replace(t, times=t.times[keep], boxes=t.boxes[keep]))
        tracks = cut
    out = []
    for s in pieces(tracks, DIARY, tuple(scene.get("size", (1920, 1080))), spots):
        came = s.came and not any(a <= s.start and b >= s.start - DIARY.look_s for a, b in paused or [])
        went = s.went and not any(a <= s.end + DIARY.look_s and b >= s.end for a, b in paused or [])
        out.append({"type": "area", "event": "stand", "kind": "vehicle", "time_s": round(s.start, 2),
                    "start": round(s.start, 2), "end": round(s.end, 2), "came": came, "went": went,
                    "track_ids": list(s.track_ids), "box": [round(v, 1) for v in s.box],
                    "end_box": [round(v, 1) for v in s.end_box]})
    return sorted(out, key=lambda e: e["time_s"])


def stand_visits(scene: dict, events: list[dict]) -> list[dict]:
    """The visits of vehicles, from the ``stand_events`` of all clips on one clock (``s``).

    A visit begins when the vehicle comes to a stand in the area and ends when it
    drives off; moving up or straightening in between does not end it. ``arrived``
    and ``departed`` say whether that was seen happening."""
    from_key: dict[tuple, dict] = {}
    found = []
    for e in (e for e in events if e["event"] == "stand"):
        s = Stand(e["s"], round(e["s"] + e["end"] - e["start"], 2), e["came"], e["went"], tuple(e["box"]),
                  tuple(e["end_box"]), tuple((round(e["s"] - e["time_s"]), i) for i in e["track_ids"]))
        from_key.setdefault((s.start, s.box), e)
        found.append(s)
    out = []
    stood = join(found, DIARY)
    for area in _vehicle_areas(scene):
        here: list[Stand] = []
        for s in stood:
            if not area.contains(foot(np.array([s.box, s.end_box], float))).any():
                continue
            q = next((q for q in reversed(here) if set(q.track_ids) & set(s.track_ids)
                      and 0 <= s.start - q.end <= SHUFFLE_S), None)
            if s.end - s.start < DIARY.min_stand_s:  # a pause; it only shows that a vehicle did go
                if q is not None and s.went:
                    q.went = True
            elif q is None:
                here.append(replace(s))
            else:
                q.end, q.went, q.end_box, q.track_ids = s.end, s.went, s.end_box, q.track_ids + s.track_ids
        for s in here:
            first = from_key[(s.start, s.box)]
            if s.came or s.went or s.end - s.start >= UNSEEN_S:
                out.append({"place": area.name, "type": "area", "event": "stay", "kind": "vehicle",
                            "time_s": first["time_s"], "s": s.start, "start_s": s.start, "end_s": s.end,
                            "duration": round(s.end - s.start, 1), "arrived": s.came, "departed": s.went,
                            "track_ids": [i for _, i in s.track_ids], "box": list(s.box), "end_box": list(s.end_box)}
                           | ({"clip": first["clip"]} if "clip" in first else {}))
    return sorted(out, key=lambda v: v["start_s"])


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


# Arrival and departure times are given only when seen happening (planning/PHONE_READY.md):
# a person moved at least this share of their box height in their first or last seconds.
# Vehicles have a stricter rule of their own (.stands).
SEEN_MOVE = 0.2


def write_log(scene: dict, scene_name: str, date: str, clips: list[str],
              per_clip: list[tuple[float, float, list[dict]]], out: Path,
              frame_wh: tuple[int, int] = (1920, 1080)) -> None:
    """Put all clips on one clock (stays cut by a clip boundary joined) and write
    ``all_events.json``, ``visits.json`` (scenes with an area) and ``events.csv``."""
    everything = join_clips(per_clip)
    joined = [e for e in everything if e["event"] != "stand"]  # those are only for the visits
    hms = lambda s: f"{int(s) // 3600:02d}:{int(s) // 60 % 60:02d}:{int(s) % 60:02d}"  # noqa: E731
    for e in joined:
        e["clock"] = hms(e["s"])
        if e["event"] == "stay":
            e["end_clock"] = hms(e["end_s"])
    (out / "all_events.json").write_text(json.dumps(
        {"scene": scene_name, "camera": scene["camera"], "date": date,
         "clips": clips, "events": joined}, indent=1) + "\n")
    if any(p["type"] == "area" for p in scene["places"]):  # a log of visits: arrived, left, stayed
        vis = visits([e for e in joined if e["kind"] != "vehicle"], per_clip[0][0], per_clip[-1][1],
                     seen_move=SEEN_MOVE, frame_w=frame_wh[0], frame_h=frame_wh[1])
        vis = sorted(vis + stand_visits(scene, everything), key=lambda v: v["start_s"])
        for v in vis:
            v["clock"], v["end_clock"] = hms(v["start_s"]), hms(v["end_s"])
        (out / "visits.json").write_text(json.dumps(
            {"scene": scene_name, "camera": scene["camera"], "date": date,
             "start": hms(per_clip[0][0]), "end": hms(per_clip[-1][1]), "visits": vis}, indent=1) + "\n")
    with open(out / "events.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "time", "place", "what", "event", "direction", "until", "minutes", "camera"])
        for e in joined:
            w.writerow([date, e["clock"], e["place"], e["kind"], e["event"], e.get("dir_word", ""),
                        e.get("end_clock", ""), round(e["duration"] / 60, 2) if "duration" in e else "", scene["camera"]])
