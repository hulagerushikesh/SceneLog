"""One memory for everything: cameras, recordings, diary entries, corrections, alerts and clicks.

A single SQLite file on the laptop (planning/TWO_WEEK_PLAN.md, D2). Two rules
shape it:

* What SceneLog wrote is never overwritten. A person's correction is kept
  beside it, so the diary can always show both, and who changed what, when.
* A person's work is never lost. When a recording is run again, corrections and
  clicks move to the matching new line (same place and kind, start times at
  most ``REMATCH_S`` apart); a corrected line with no match stays in the diary.

Times are seconds since midnight on the recording's date.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
from pathlib import Path

from .alerts import like_key
from .matching import iou

VERSION = 4
REMATCH_S = 5.0
FIELDS = ("start_s", "end_s", "direction", "what", "removed")  # what a person may correct

SCHEMA = """
CREATE TABLE cameras (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, scene TEXT NOT NULL, added_at TEXT NOT NULL);
CREATE TABLE recordings (
  id INTEGER PRIMARY KEY, camera_id INTEGER NOT NULL REFERENCES cameras(id) ON DELETE CASCADE,
  date TEXT NOT NULL, start_s REAL NOT NULL, end_s REAL NOT NULL, sources TEXT NOT NULL, added_at TEXT NOT NULL,
  UNIQUE (camera_id, date, start_s));
CREATE TABLE entries (
  id INTEGER PRIMARY KEY, recording_id INTEGER NOT NULL REFERENCES recordings(id) ON DELETE CASCADE,
  place TEXT NOT NULL, kind TEXT NOT NULL, what TEXT, direction TEXT,
  start_s REAL NOT NULL, end_s REAL, arrival_seen INTEGER, leaving_seen INTEGER,
  detail TEXT NOT NULL DEFAULT '{}', by_person INTEGER NOT NULL DEFAULT 0);
CREATE INDEX entries_by_time ON entries (recording_id, start_s);
CREATE TABLE corrections (
  id INTEGER PRIMARY KEY, entry_id INTEGER NOT NULL REFERENCES entries(id) ON DELETE CASCADE,
  field TEXT NOT NULL, value TEXT, who TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE alerts (
  id INTEGER PRIMARY KEY, entry_id INTEGER NOT NULL REFERENCES entries(id) ON DELETE CASCADE,
  rule TEXT NOT NULL, name TEXT NOT NULL, s REAL NOT NULL, UNIQUE (entry_id, rule));
CREATE TABLE clicks (
  id INTEGER PRIMARY KEY, alert_id INTEGER NOT NULL REFERENCES alerts(id) ON DELETE CASCADE,
  useful INTEGER NOT NULL, who TEXT NOT NULL, at TEXT NOT NULL);
"""
JOBS = """
CREATE TABLE jobs (
  id INTEGER PRIMARY KEY, camera_id INTEGER NOT NULL REFERENCES cameras(id) ON DELETE CASCADE,
  scene TEXT NOT NULL, video TEXT NOT NULL, started TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'waiting',
  done INTEGER NOT NULL DEFAULT 0, parts INTEGER, part_s REAL, note TEXT, added_at TEXT NOT NULL);
"""
PRIVACY = """
CREATE TABLE people (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, manager INTEGER NOT NULL,
  password TEXT NOT NULL, added_at TEXT NOT NULL);
CREATE TABLE opened (id INTEGER PRIMARY KEY, at TEXT NOT NULL, who TEXT NOT NULL, what TEXT NOT NULL, about TEXT NOT NULL);
CREATE INDEX opened_by_time ON opened (at);
CREATE TABLE settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
# A camera's address often holds its name and password. It lives only in this table: never in the scene
# (which every signed-in person can see), in a list, a log or an error text.
LIVE = """
CREATE TABLE live (
  camera_id INTEGER PRIMARY KEY REFERENCES cameras(id) ON DELETE CASCADE,
  address TEXT NOT NULL, watching INTEGER NOT NULL DEFAULT 0);
"""
CHANGES = {1: SCHEMA, 2: JOBS, 3: PRIVACY, 4: LIVE}  # what each version added; an older file is brought up step by step


def source_at(sources: list[dict], s: float, clip: str | None = None) -> dict | None:
    """The kept video file that shows the time ``s``; where two do, the one called ``clip``, or else the one that holds it."""
    src = sorted((x for x in sources if x["start_s"] <= s <= x["end_s"] + 1 and x.get("video")), key=lambda x: s > x["end_s"])
    return next((x for x in src if x["name"] == clip), src[0] if src else None)


def _apart(old, e: dict) -> float:
    """How far the spots of a kept line and a new one are apart: 0 is the same box, 1 is no overlap or not known."""
    a, b = json.loads(old["detail"]).get("box"), (e.get("detail") or {}).get("box")
    return 1 - iou(a, b) if a and b else 1.0


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


class Store:
    def __init__(self, path):
        self.path = Path(path)
        if not self.path.exists():
            os.close(os.open(self.path, os.O_CREAT | os.O_WRONLY, 0o600))  # no other account on the laptop can read it
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("PRAGMA secure_delete = ON")  # what is deleted is also wiped from the file
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        for v in range(version + 1, VERSION + 1):
            self.db.executescript(f"BEGIN; {CHANGES[v]} PRAGMA user_version = {v}; COMMIT;")
        if version > VERSION:
            raise ValueError(f"{self.path.name} was made by another version of SceneLog ({version}, not {VERSION})")

    def close(self) -> None:
        self.db.close()

    # -- settings ----------------------------------------------------------------
    def setting(self, name: str, default=None):
        r = self.db.execute("SELECT value FROM settings WHERE name = ?", (name,)).fetchone()
        return json.loads(r[0]) if r else default

    def set_setting(self, name: str, value) -> None:
        with self.db:
            self.db.execute("INSERT INTO settings (name, value) VALUES (?, ?) "
                            "ON CONFLICT (name) DO UPDATE SET value = excluded.value", (name, json.dumps(value)))

    # -- cameras and recordings --------------------------------------------------
    def camera(self, name: str, scene: dict) -> int:
        """Add a camera, or update its scene."""
        with self.db:
            self.db.execute("INSERT INTO cameras (name, scene, added_at) VALUES (?, ?, ?) "
                            "ON CONFLICT (name) DO UPDATE SET scene = excluded.scene", (name, json.dumps(scene), _now()))
        return self.db.execute("SELECT id FROM cameras WHERE name = ?", (name,)).fetchone()[0]

    def recording(self, camera_id: int, date: str, start_s: float, end_s: float, sources: list[str]) -> int:
        """Add a stretch of video, or update it when the same start is added again."""
        with self.db:
            self.db.execute(
                "INSERT INTO recordings (camera_id, date, start_s, end_s, sources, added_at) VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (camera_id, date, start_s) DO UPDATE SET end_s = excluded.end_s, sources = excluded.sources, "
                "added_at = excluded.added_at",  # its video is here again, so its days start again
                (camera_id, date, start_s, end_s, json.dumps(sources), _now()))
        return self.db.execute("SELECT id FROM recordings WHERE camera_id = ? AND date = ? AND start_s = ?",
                               (camera_id, date, start_s)).fetchone()[0]

    def forget_recording(self, recording_id: int) -> bool:
        """Drop a stretch of video with its lines, unless a person has worked on one of them."""
        rows = self.db.execute("SELECT id, by_person FROM entries WHERE recording_id = ?", (recording_id,)).fetchall()
        if any(r["by_person"] or self._touched(r["id"]) for r in rows):
            return False
        with self.db:
            self.db.execute("DELETE FROM recordings WHERE id = ?", (recording_id,))
        return True

    def take_over(self, recording_id: int, others: list[int], from_s: float, to_s: float) -> None:
        """Lines of ``others`` that start in this stretch, its end not included, belong to this recording from now on, with all people did to them."""
        with self.db:
            self.db.executemany("UPDATE entries SET recording_id = ? WHERE recording_id = ? AND start_s >= ? AND start_s < ?",
                                [(recording_id, o, from_s, to_s) for o in others if o != recording_id])

    # -- videos to read --------------------------------------------------------------
    def add_job(self, camera_id: int, scene: dict, video: str, started: str) -> int:
        """Put a video in line to be read; it keeps the drawing it was added with."""
        with self.db:
            return self.db.execute("INSERT INTO jobs (camera_id, scene, video, started, added_at) VALUES (?, ?, ?, ?, ?)",
                                   (camera_id, json.dumps(scene), video, started, _now())).lastrowid

    def jobs(self) -> list[dict]:
        rows = self.db.execute("SELECT j.*, c.name AS camera FROM jobs j JOIN cameras c ON c.id = j.camera_id "
                               "ORDER BY j.id DESC").fetchall()
        return [dict(r) | {"scene": json.loads(r["scene"])} for r in rows]

    def update_job(self, job_id: int, **what) -> None:
        if not set(what) <= {"state", "done", "parts", "part_s", "note"}:
            raise ValueError(f"unknown job field in {sorted(what)}")
        with self.db:
            self.db.execute(f"UPDATE jobs SET {', '.join(f'{k} = ?' for k in what)} WHERE id = ?", (*what.values(), job_id))

    def remove_job(self, job_id: int) -> None:
        with self.db:
            self.db.execute("DELETE FROM jobs WHERE id = ?", (job_id,))

    # -- live cameras ----------------------------------------------------------------
    def set_live(self, camera_id: int, address: str) -> None:
        with self.db:
            self.db.execute("INSERT INTO live (camera_id, address) VALUES (?, ?) "
                            "ON CONFLICT (camera_id) DO UPDATE SET address = excluded.address", (camera_id, address))

    def live(self) -> list[dict]:
        """Cameras with a network address; the address must not leave the background helper."""
        rows = self.db.execute("SELECT l.*, c.name AS camera, c.scene FROM live l JOIN cameras c ON c.id = l.camera_id "
                               "ORDER BY c.name").fetchall()
        return [dict(r) | {"scene": json.loads(r["scene"]), "watching": bool(r["watching"])} for r in rows]

    def watch(self, camera_id: int, on: bool) -> None:
        with self.db:
            self.db.execute("UPDATE live SET watching = ? WHERE camera_id = ?", (int(on), camera_id))

    def forget_live(self, camera_id: int) -> None:
        with self.db:
            self.db.execute("DELETE FROM live WHERE camera_id = ?", (camera_id,))

    # -- entries -------------------------------------------------------------------
    def save_entries(self, recording_id: int, entries: list[dict]) -> list[int]:
        """Write SceneLog's lines for a recording, replacing its earlier lines but no person's work.

        An entry: place, kind, start_s, and optionally what, direction, end_s,
        arrival_seen, leaving_seen, detail (a dict), alerts ([{rule, name, s}])."""
        with self.db:
            before = self.db.execute("SELECT * FROM entries WHERE recording_id = ? AND by_person = 0",
                                     (recording_id,)).fetchall()
            same = {}
            for o in before:
                same.setdefault((o["place"], o["kind"], o["what"], o["start_s"]), []).append(o)
            pairs = [(_apart(o, e), o["id"], j) for j, e in enumerate(entries)
                     for o in same.get((e["place"], e["kind"], e.get("what"), e["start_s"]), [])]
            ids, kept, was = [], set(), {}
            for _, old, j in sorted(pairs):  # several vehicles are there from the first picture on: each keeps its own line
                if old not in kept and j not in was:
                    kept.add(old)
                    was[j] = old
            for j, e in enumerate(entries):
                old = was.get(j)
                if old is not None:  # the same line, perhaps longer now: it keeps its number
                    ids.append(old)
                    self._again(old, e)
                    continue
                cur = self.db.execute(
                    "INSERT INTO entries (recording_id, place, kind, what, direction, start_s, end_s, arrival_seen, "
                    "leaving_seen, detail) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (recording_id, e["place"], e["kind"], e.get("what"), e.get("direction"), e["start_s"],
                     e.get("end_s"), e.get("arrival_seen"), e.get("leaving_seen"), json.dumps(e.get("detail", {}))))
                ids.append(cur.lastrowid)
                for a in e.get("alerts", []):
                    self.db.execute("INSERT INTO alerts (entry_id, rule, name, s) VALUES (?, ?, ?, ?)",
                                    (cur.lastrowid, a["rule"], a["name"], a["s"]))
            new = [(e, i) for e, i in zip(entries, ids, strict=True) if i not in kept]
            left = self._carry_over([o for o in before if o["id"] not in kept], [e for e, _ in new], [i for _, i in new])
            self._into_longer(left, entries, ids)
        return ids

    def _again(self, entry_id: int, e: dict) -> None:
        """Bring a line up to date in place, so what a page shows and people's clicks stay valid."""
        detail = e.get("detail", {})
        was = json.loads(self.db.execute("SELECT detail FROM entries WHERE id = ?", (entry_id,)).fetchone()[0])
        if "look" in was and was.get("box") == detail.get("box"):  # the same vehicle: no need to look again
            detail = detail | {"look": was["look"]}
        self.db.execute("UPDATE entries SET direction = ?, end_s = ?, arrival_seen = ?, leaving_seen = ?, detail = ? WHERE id = ?",
                        (e.get("direction"), e.get("end_s"), e.get("arrival_seen"), e.get("leaving_seen"),
                         json.dumps(detail), entry_id))
        rules = [a["rule"] for a in e.get("alerts", [])]
        for a in self.db.execute("SELECT id, rule FROM alerts WHERE entry_id = ?", (entry_id,)).fetchall():
            if a["rule"] not in rules:
                self.db.execute("DELETE FROM alerts WHERE id = ?", (a["id"],))
        for a in e.get("alerts", []):
            self.db.execute("INSERT INTO alerts (entry_id, rule, name, s) VALUES (?, ?, ?, ?) ON CONFLICT (entry_id, rule) "
                            "DO UPDATE SET name = excluded.name, s = excluded.s", (entry_id, a["rule"], a["name"], a["s"]))

    def _carry_over(self, before, entries: list[dict], ids: list[int]) -> list:
        """What people did goes to the line that starts at the same moment. Returns the earlier lines that found none."""
        touched = [o for o in before if self._touched(o["id"])]
        pairs = sorted((_apart(o, e) > 0.5, abs(o["start_s"] - e["start_s"]), _apart(o, e), i, j) for i, o in enumerate(touched)
                       for j, e in enumerate(entries)
                       if o["place"] == e["place"] and o["kind"] == e["kind"]
                       and abs(o["start_s"] - e["start_s"]) <= REMATCH_S)
        moved, taken = set(), set()
        for *_, i, j in pairs:
            if i in moved or j in taken:
                continue
            self._move_answers(touched[i]["id"], ids[j])
            self.db.execute("UPDATE corrections SET entry_id = ? WHERE entry_id = ?", (ids[j], touched[i]["id"]))
            moved.add(i)
            taken.add(j)
        gone = {touched[i]["id"] for i in moved}
        self._drop([o for o in before if o["id"] in gone or not self._touched(o["id"])])
        return [o for i, o in enumerate(touched) if i not in moved]

    def _into_longer(self, left: list, entries: list[dict], ids: list[int]) -> None:
        """A line that now starts at another moment, because the file before it was added later: what people did goes to
        the line of the same spot that runs over the same time, unless a person already did the same to that one."""
        last = lambda e: e["start_s"] if e["end_s"] is None else e["end_s"]  # noqa: E731
        pairs = sorted((abs(o["start_s"] - e["start_s"]), _apart(o, e), i, j) for i, o in enumerate(left) for j, e in enumerate(entries)
                       if o["place"] == e["place"] and o["kind"] == e["kind"] and _apart(o, e) <= 0.5
                       and min(last(o), last(e | {"end_s": e.get("end_s")})) > max(o["start_s"], e["start_s"]))
        moved, taken = set(), set()
        for *_, i, j in pairs:
            if i in moved or j in taken:
                continue
            if not self._answered(ids[j]):
                self._move_answers(left[i]["id"], ids[j])
            if not self._corrected(ids[j]):
                self.db.execute("UPDATE corrections SET entry_id = ? WHERE entry_id = ?", (ids[j], left[i]["id"]))
            moved.add(i)
            taken.add(j)
        self._drop(left)

    def _move_answers(self, old: int, new: int) -> None:
        self.db.execute("UPDATE clicks SET alert_id = (SELECT n.id FROM alerts n JOIN alerts o ON o.rule = n.rule WHERE o.id = clicks.alert_id "
                        "AND n.entry_id = ?2) WHERE alert_id IN (SELECT o.id FROM alerts o JOIN alerts n ON n.rule = o.rule "
                        "WHERE o.entry_id = ?1 AND n.entry_id = ?2)", (old, new))

    def _drop(self, lines: list) -> None:
        for o in lines:  # what still holds a person's correction stays; the rest was SceneLog's own
            if not self._corrected(o["id"]):
                self.db.execute("DELETE FROM entries WHERE id = ?", (o["id"],))

    def _corrected(self, entry_id: int) -> bool:
        return self.db.execute("SELECT 1 FROM corrections WHERE entry_id = ?", (entry_id,)).fetchone() is not None

    def _answered(self, entry_id: int) -> bool:
        return self.db.execute("SELECT 1 FROM clicks JOIN alerts ON alerts.id = clicks.alert_id WHERE alerts.entry_id = ?",
                               (entry_id,)).fetchone() is not None

    def _touched(self, entry_id: int) -> bool:
        return self._corrected(entry_id) or self._answered(entry_id)

    def add_by_hand(self, recording_id: int, who: str, place: str, kind: str, start_s: float, **more) -> int:
        """A line SceneLog missed, written by a person."""
        with self.db:
            return self.db.execute(
                "INSERT INTO entries (recording_id, place, kind, what, direction, start_s, end_s, arrival_seen, "
                "leaving_seen, detail, by_person) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, 1)",
                (recording_id, place, kind, more.get("what"), more.get("direction"), start_s, more.get("end_s"),
                 int(more.get("end_s") is not None), json.dumps({"added_by": who, "added_at": _now()}))).lastrowid

    def correct(self, entry_id: int, field: str, value, who: str) -> None:
        """Keep a person's correction beside SceneLog's own value."""
        if field not in FIELDS:
            raise ValueError(f"cannot correct {field!r}; expected one of {FIELDS}")
        if not self.db.execute("SELECT 1 FROM entries WHERE id = ?", (entry_id,)).fetchone():
            raise KeyError(f"no diary line {entry_id}")
        with self.db:
            self.db.execute("INSERT INTO corrections (entry_id, field, value, who, at) VALUES (?, ?, ?, ?, ?)",
                            (entry_id, field, json.dumps(value), who, _now()))

    def undo(self, entry_id: int) -> bool:
        """Take back the last correction of a line."""
        with self.db:
            return self.db.execute("DELETE FROM corrections WHERE id = (SELECT max(id) FROM corrections WHERE entry_id = ?)",
                                   (entry_id,)).rowcount > 0

    # -- reading ---------------------------------------------------------------------
    def cameras(self) -> list[dict]:
        """Every camera with its scene and the days it has video for, newest day first."""
        out = []
        for c in self.db.execute("SELECT * FROM cameras ORDER BY name").fetchall():
            days = self.db.execute(
                "SELECT r.date, (SELECT count(*) FROM entries e JOIN recordings q ON q.id = e.recording_id "
                "WHERE q.camera_id = r.camera_id AND q.date = r.date) AS lines FROM recordings r "
                "WHERE r.camera_id = ? GROUP BY r.date ORDER BY r.date DESC", (c["id"],)).fetchall()
            out.append({"name": c["name"], "scene": json.loads(c["scene"]), "days": [dict(d) for d in days]})
        return out

    def recordings(self, camera: str, date: str) -> list[dict]:
        rows = self.db.execute("SELECT r.* FROM recordings r JOIN cameras c ON c.id = r.camera_id "
                               "WHERE c.name = ? AND r.date = ? ORDER BY r.start_s", (camera, date)).fetchall()
        return [dict(r) | {"sources": json.loads(r["sources"])} for r in rows]

    def unnamed(self) -> list[int]:
        """The vehicles SceneLog has not yet looked at more closely (``scenelog.names``), newest first;
        also those named before colours were."""
        return [r[0] for r in self.db.execute(
            "SELECT e.id FROM entries e JOIN recordings r ON r.id = e.recording_id WHERE e.by_person = 0 "
            "AND COALESCE(e.what, 'vehicle') = 'vehicle' AND json_extract(e.detail, '$.box') IS NOT NULL "
            "AND (json_extract(e.detail, '$.look') IS NULL OR (json_type(e.detail, '$.look.near') IS NOT NULL "
            "AND json_type(e.detail, '$.look.colour') IS NULL)) ORDER BY r.date DESC, e.start_s DESC")]

    def save_look(self, entry_id: int, box: list, look: dict) -> None:
        """Keep what the closer look found, unless the line has meanwhile become about another moment."""
        with self.db:
            r = self.db.execute("SELECT detail FROM entries WHERE id = ?", (entry_id,)).fetchone()
            if r and (detail := json.loads(r["detail"])).get("box") == box:
                self.db.execute("UPDATE entries SET detail = ? WHERE id = ?", (json.dumps(detail | {"look": look}), entry_id))

    def moment(self, entry_id: int, end: bool = False, near: bool = False) -> dict | None:
        """Where to look for a line's first (or last) moment: {video, dets, t, box, shapes, about, person,
        camera, date, s, removed}, ``t`` in seconds into that video and ``s`` in the day; None when its video is not known or no longer kept.
        ``near`` asks for the moment nearby at which the vehicle is seen best, where that is known."""
        r = self.db.execute("SELECT e.start_s, e.end_s, e.detail, e.place, e.what, r.date, r.sources, c.scene, c.name, "
                            "(SELECT value FROM corrections WHERE entry_id = e.id AND field = 'removed' ORDER BY id DESC LIMIT 1) AS removed FROM entries e "
                            "JOIN recordings r ON r.id = e.recording_id JOIN cameras c ON c.id = r.camera_id "
                            "WHERE e.id = ?", (entry_id,)).fetchone()
        if r is None or (end and r["end_s"] is None):
            return None
        detail, s = json.loads(r["detail"]), r["end_s"] if end else r["start_s"]
        box = detail.get("end_box") if end else detail.get("box")
        src = source_at(json.loads(r["sources"]), s, None if end else detail.get("clip"))
        if not src or not box:
            return None
        shapes = [p.get("line") or p.get("polygon") for p in json.loads(r["scene"]).get("places", [])]
        at, t = dt.timedelta(seconds=int(s)), s - src["start_s"]
        if near and not end and (best := (detail.get("look") or {}).get("near")):
            t, box = best["clip_s"], best["box"]
        return {"video": src["video"], "dets": src.get("dets"), "t": t, "box": box,
                "shapes": [x for x in shapes if x], "about": f"{r['name']}, {r['date']}, {r['place']} at {at}",
                "person": r["what"] == "person", "camera": r["name"], "date": r["date"], "s": s, "removed": r["removed"] == "true"}

    def diary(self, camera: str | None = None, date: str | None = None, from_s: float | None = None,
              to_s: float | None = None, with_removed: bool = False) -> list[dict]:
        """Diary lines in time order, corrections applied. ``original`` holds SceneLog's own
        values for every corrected field."""
        rows = self.db.execute(
            "SELECT e.*, r.date, c.name AS camera FROM entries e JOIN recordings r ON r.id = e.recording_id "
            "JOIN cameras c ON c.id = r.camera_id WHERE (?1 IS NULL OR c.name = ?1) AND (?2 IS NULL OR r.date = ?2)",
            (camera, date)).fetchall()
        fixes: dict[int, list] = {}
        for f in self.db.execute("SELECT * FROM corrections ORDER BY id"):
            fixes.setdefault(f["entry_id"], []).append(f)
        out = []
        for r in rows:
            e = dict(r)
            e["detail"] = json.loads(e["detail"])
            e["by_person"] = bool(e["by_person"])
            e["removed"], e["original"], e["corrected_by"] = False, {}, None
            for f in fixes.get(e["id"], []):
                e["original"].setdefault(f["field"], e[f["field"]])
                e[f["field"]] = json.loads(f["value"])
                e["corrected_by"] = f["who"]
                if f["field"] == "start_s":
                    e["arrival_seen"] = 1
                if f["field"] == "end_s":
                    e["leaving_seen"] = int(e["end_s"] is not None)
            last = e["end_s"] if e["end_s"] is not None else e["start_s"]
            if (from_s is not None and last < from_s) or (to_s is not None and e["start_s"] > to_s):
                continue
            if e["removed"] and not with_removed:
                continue
            out.append(e)
        return sorted(out, key=lambda e: (e["date"], e["start_s"], e["id"]))

    # -- alerts ------------------------------------------------------------------------
    def alerts(self, camera: str | None = None, date: str | None = None) -> list[dict]:
        """Alerts in time order with the last click on each (``useful``: True, False or None).

        ``like`` says which alerts count as alike on a camera (``scenelog.alerts.like_key``), ``alike``
        says it in words, and ``hidden`` is True when a person chose to hide alerts like it."""
        rows = self.db.execute(
            "SELECT a.*, r.date, c.name AS camera, e.direction, e.detail, (SELECT useful FROM clicks WHERE alert_id = a.id ORDER BY id DESC LIMIT 1) "
            "AS useful FROM alerts a JOIN entries e ON e.id = a.entry_id JOIN recordings r ON r.id = e.recording_id "
            "JOIN cameras c ON c.id = r.camera_id WHERE (?1 IS NULL OR c.name = ?1) AND (?2 IS NULL OR r.date = ?2) "
            "ORDER BY r.date, a.s, a.id", (camera, date)).fetchall()
        mutes = {(m["camera"], m["like"]) for m in self.muted()}
        out = []
        for r in rows:
            a = dict(r) | {"useful": None if r["useful"] is None else bool(r["useful"])}
            seen, way = json.loads(a.pop("detail")), a.pop("direction")
            a["like"] = like_key(a["rule"], {"colour": seen.get("colour") or "", "dir": way or ""})
            a["alike"] = ", ".join(x for x in (a["name"], seen.get("colour"), seen.get("dir_word") or way) if x)
            out.append(a | {"hidden": (a["camera"], a["like"]) in mutes})
        return out

    def muted(self) -> list[dict]:
        """The kinds of alert people chose to hide: {camera, like, alike, who, at}. The alerts themselves are kept."""
        return self.setting("muted", [])

    def mute(self, camera: str, like: str, alike: str, on: bool, who: str) -> None:
        rest = [m for m in self.muted() if (m["camera"], m["like"]) != (camera, like)]
        new = [{"camera": camera, "like": like, "alike": alike, "who": who, "at": _now()}] if on else []
        self.set_setting("muted", rest + new)

    def click(self, alert_ids: list[int], useful: bool, who: str) -> None:
        """One answer for each of these saved alerts: all are written, or none."""
        with self.db:
            self.db.executemany("INSERT INTO clicks (alert_id, useful, who, at) VALUES (?, ?, ?, ?)",
                                [(i, int(useful), who, _now()) for i in alert_ids])
