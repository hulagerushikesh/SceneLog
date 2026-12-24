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

VERSION = 3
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
CHANGES = {1: SCHEMA, 2: JOBS, 3: PRIVACY}  # what each version added; an older file is brought up step by step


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

    # -- entries -------------------------------------------------------------------
    def save_entries(self, recording_id: int, entries: list[dict]) -> list[int]:
        """Write SceneLog's lines for a recording, replacing its earlier lines but no person's work.

        An entry: place, kind, start_s, and optionally what, direction, end_s,
        arrival_seen, leaving_seen, detail (a dict), alerts ([{rule, name, s}])."""
        with self.db:
            before = self.db.execute("SELECT * FROM entries WHERE recording_id = ? AND by_person = 0",
                                     (recording_id,)).fetchall()
            ids = []
            for e in entries:
                cur = self.db.execute(
                    "INSERT INTO entries (recording_id, place, kind, what, direction, start_s, end_s, arrival_seen, "
                    "leaving_seen, detail) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (recording_id, e["place"], e["kind"], e.get("what"), e.get("direction"), e["start_s"],
                     e.get("end_s"), e.get("arrival_seen"), e.get("leaving_seen"), json.dumps(e.get("detail", {}))))
                ids.append(cur.lastrowid)
                for a in e.get("alerts", []):
                    self.db.execute("INSERT INTO alerts (entry_id, rule, name, s) VALUES (?, ?, ?, ?)",
                                    (cur.lastrowid, a["rule"], a["name"], a["s"]))
            self._carry_over(before, entries, ids)
        return ids

    def _carry_over(self, before, entries: list[dict], ids: list[int]) -> None:
        touched = [o for o in before if self._touched(o["id"])]
        pairs = sorted((abs(o["start_s"] - e["start_s"]), i, j) for i, o in enumerate(touched)
                       for j, e in enumerate(entries)
                       if o["place"] == e["place"] and o["kind"] == e["kind"]
                       and abs(o["start_s"] - e["start_s"]) <= REMATCH_S)
        moved, taken = set(), set()
        for _, i, j in pairs:
            if i in moved or j in taken:
                continue
            old_alerts = self.db.execute("SELECT * FROM alerts WHERE entry_id = ?", (touched[i]["id"],)).fetchall()
            homes = {a["rule"]: self.db.execute("SELECT id FROM alerts WHERE entry_id = ? AND rule = ?",
                                                (ids[j], a["rule"])).fetchone() for a in old_alerts}
            for a in old_alerts:
                if homes[a["rule"]]:
                    self.db.execute("UPDATE clicks SET alert_id = ? WHERE alert_id = ?", (homes[a["rule"]][0], a["id"]))
            self.db.execute("UPDATE corrections SET entry_id = ? WHERE entry_id = ?", (ids[j], touched[i]["id"]))
            moved.add(i)
            taken.add(j)
        for o in before:  # what still holds a person's correction stays; the rest was SceneLog's own
            if not self.db.execute("SELECT 1 FROM corrections WHERE entry_id = ?", (o["id"],)).fetchone():
                self.db.execute("DELETE FROM entries WHERE id = ?", (o["id"],))

    def _touched(self, entry_id: int) -> bool:
        return self.db.execute(
            "SELECT EXISTS (SELECT 1 FROM corrections WHERE entry_id = ?1) OR EXISTS "
            "(SELECT 1 FROM clicks JOIN alerts ON alerts.id = clicks.alert_id WHERE alerts.entry_id = ?1)",
            (entry_id,)).fetchone()[0] == 1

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

    def moment(self, entry_id: int, end: bool = False) -> dict | None:
        """Where to look for a line's first (or last) moment: {video, dets, t, box, shapes, about},
        ``t`` in seconds into that video; None when its video is not known or no longer kept."""
        r = self.db.execute("SELECT e.start_s, e.end_s, e.detail, e.place, r.date, r.sources, c.scene, c.name FROM entries e "
                            "JOIN recordings r ON r.id = e.recording_id JOIN cameras c ON c.id = r.camera_id "
                            "WHERE e.id = ?", (entry_id,)).fetchone()
        if r is None or (end and r["end_s"] is None):
            return None
        detail, s = json.loads(r["detail"]), r["end_s"] if end else r["start_s"]
        box = detail.get("end_box") if end else detail.get("box")
        src = [x for x in json.loads(r["sources"]) if x["start_s"] <= s <= x["end_s"] + 1 and x.get("video")]
        if not src or not box:
            return None
        src = next((x for x in src if not end and x["name"] == detail.get("clip")), src[0])
        shapes = [p.get("line") or p.get("polygon") for p in json.loads(r["scene"]).get("places", [])]
        at = dt.timedelta(seconds=int(s))
        return {"video": src["video"], "dets": src.get("dets"), "t": s - src["start_s"], "box": box,
                "shapes": [x for x in shapes if x], "about": f"{r['name']}, {r['date']}, {r['place']} at {at}"}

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
        """Alerts in time order with the last click on each (``useful``: True, False or None)."""
        rows = self.db.execute(
            "SELECT a.*, r.date, c.name AS camera, (SELECT useful FROM clicks WHERE alert_id = a.id ORDER BY id DESC LIMIT 1) "
            "AS useful FROM alerts a JOIN entries e ON e.id = a.entry_id JOIN recordings r ON r.id = e.recording_id "
            "JOIN cameras c ON c.id = r.camera_id WHERE (?1 IS NULL OR c.name = ?1) AND (?2 IS NULL OR r.date = ?2) "
            "ORDER BY r.date, a.s, a.id", (camera, date)).fetchall()
        return [dict(r) | {"useful": None if r["useful"] is None else bool(r["useful"])} for r in rows]

    def click(self, alert_id: int, useful: bool, who: str) -> None:
        with self.db:
            self.db.execute("INSERT INTO clicks (alert_id, useful, who, at) VALUES (?, ?, ?, ?)",
                            (alert_id, int(useful), who, _now()))
