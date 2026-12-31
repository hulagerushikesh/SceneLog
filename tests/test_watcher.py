import datetime as dt
import json
import time

import pytest

from scenelog.store import Store
from scenelog.watcher import Watcher

# stands in for scripts/live_camera.py: one visit that grows, then waits to be stopped
FAKE = '''
import argparse, json, pathlib, signal, sys, time
ap = argparse.ArgumentParser()
for a in ("--scene", "--work", "--camera", "--detector"): ap.add_argument(a)
a = ap.parse_args(); url = sys.stdin.readline().strip()
signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
work = pathlib.Path(a.work); open(work / "began", "a").write(url + "\\n")
if url.endswith("crash"): sys.exit(1)
say = lambda **d: print(json.dumps(d), flush=True)
say(state="lost", why="The camera does not answer"); say(state="lost")
out = work / f"live-{a.camera}-2026-12-30-1"; out.mkdir(exist_ok=True)
def write(end):
    v = {"place": "bay", "kind": "vehicle", "start_s": 32500.0, "end_s": end, "arrived": True, "departed": False, "time_s": 100.0, "box": [1, 2, 3, 4], "end_box": [1, 2, 3, 4], "clip": "c"}
    (out / "all_events.json").write_text(json.dumps({"camera": "Yard", "date": "2026-12-30", "clips": ["c"], "events": []}))
    (out / "visits.json").write_text(json.dumps({"visits": [v]}))
    (out / "sources.json").write_text(json.dumps({"start_s": 32400.0, "sources": [{"name": "c", "start_s": 32400.0, "end_s": end, "paused": []}]}))
    say(diary=str(out))
try:
    if not url.endswith("down"):
        write(32600.0); say(state="watching", behind=0.3, dropped=0, video=True)
    time.sleep(60)
finally:
    write(32700.0)
'''
SCENE = {"places": [{"name": "bay", "type": "area", "polygon": [[0, 0], [9, 0], [9, 9]]}],
         "rules": [{"id": "long_1", "name": "In bay over 1 minutes", "type": "stay_longer", "minutes": 1, "place": "bay"}]}


@pytest.fixture
def live(tmp_path, monkeypatch):
    monkeypatch.setattr("scenelog.watcher.LOOK_S", 0.02)
    monkeypatch.setattr("scenelog.watcher.AGAIN_S", 0.2)
    (tmp_path / "fake.py").write_text(FAKE)
    store = Store(tmp_path / "s.db")
    cam = store.camera("Yard", SCENE)
    w = Watcher(tmp_path / "s.db", tmp_path / "work", tmp_path / "fake.py", "none.onnx")
    w.start()
    yield store, cam, w, tmp_path / "work"
    w.close()
    store.close()


def until(test, limit=10.0):
    t = time.time()
    while not test():
        assert time.time() - t < limit, "took too long"
        time.sleep(0.02)


def test_a_watched_day_grows_in_the_diary_and_stop_saves_the_rest(live):
    store, cam, w, _ = live
    store.set_live(cam, "rtsp://x/ok")
    store.watch(cam, True)
    until(lambda: w.state(cam).get("state") == "watching" and store.diary("Yard", "2026-12-30"))
    (a,) = store.diary("Yard", "2026-12-30")
    (alert,) = store.alerts("Yard", "2026-12-30")
    store.click([alert["id"]], True, "someone")
    store.watch(cam, False)
    until(lambda: store.diary("Yard", "2026-12-30")[0]["end_s"] == 32700.0)
    (b,) = store.diary("Yard", "2026-12-30")
    assert a["id"] == b["id"] and len(store.recordings("Yard", "2026-12-30")) == 1
    assert store.alerts("Yard", "2026-12-30")[0]["id"] == alert["id"]  # the click still belongs to it
    until(lambda: w.state(cam) == {})


def test_a_new_alert_is_told_once_though_the_day_is_written_again(live, monkeypatch):
    store, cam, w, _ = live
    monkeypatch.setattr("scenelog.tell.dt.datetime", type("Then", (dt.datetime,), {"now": classmethod(lambda c: c(2026, 12, 30, 9, 5))}))
    told = []
    w.tell = told.append
    store.set_live(cam, "rtsp://x/ok")
    store.watch(cam, True)
    until(lambda: told)
    store.watch(cam, False)
    until(lambda: store.diary("Yard", "2026-12-30")[0]["end_s"] == 32700.0)
    assert [(n["camera"], n["title"], n["text"], n["s"]) for n in told] == [("Yard", "In bay over 1 minutes", "Yard, 9:02 am", 32560.0)]


def test_a_notice_that_fails_does_not_cost_the_diary(live, monkeypatch):
    store, cam, w, _ = live
    monkeypatch.setattr("scenelog.watcher.news", lambda *a: 1 / 0)
    w.tell = print
    store.set_live(cam, "rtsp://x/ok")
    store.watch(cam, True)
    until(lambda: store.alerts("Yard", "2026-12-30") and w.state(cam).get("state") == "watching")


def test_a_lost_camera_says_why_and_since_when(live):
    store, cam, w, _ = live
    store.set_live(cam, "rtsp://x/down")
    store.watch(cam, True)
    until(lambda: w.state(cam).get("state") == "lost")
    time.sleep(0.1)
    assert w.state(cam)["why"] == "The camera does not answer" and len(w.state(cam)["since"]) == 5


def test_a_crash_or_a_new_address_begins_again(live):
    store, cam, w, work = live
    store.set_live(cam, "rtsp://x/crash")
    store.watch(cam, True)
    began = lambda: (work / "began").read_text().split() if (work / "began").exists() else []  # noqa: E731
    until(lambda: len(began()) >= 2)
    store.set_live(cam, "rtsp://x/ok")
    until(lambda: w.state(cam).get("state") == "watching")
    assert "rtsp" not in json.dumps(w.state(cam)) and all("rtsp" not in p.read_text() for p in work.glob("live-*.log"))
