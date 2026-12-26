import json
import time

import pytest

from scenelog.runner import Runner
from scenelog.store import Store

# stands in for scripts/phone_run.py: three "parts", kept on disk, then one visit
FAKE = '''
import argparse, json, pathlib, sys, time
ap = argparse.ArgumentParser()
for a in ("--scene", "--video", "--out", "--start"): ap.add_argument(a)
a = ap.parse_args(); out = pathlib.Path(a.out)
if a.video.endswith("bad.mov"): sys.exit(1)
done = lambda: len(list(out.glob("part-*")))
print(json.dumps({"parts": 3, "parts_done": done()}), flush=True)
for i in range(done(), 3):
    time.sleep(float(a.video.split("_")[-2]))
    (out / f"part-{i}").write_text("x"); (out / "order").open("a").write(f"{i}")
    print(json.dumps({"part": i + 1, "of": 3, "seconds": 1.0}), flush=True)
visit = {"place": "bay", "kind": "vehicle", "start_s": 32500.0, "end_s": 33000.0, "arrived": True, "departed": False, "time_s": 100.0, "box": [1, 2, 3, 4], "end_box": [1, 2, 3, 4], "clip": "c"}
(out / "all_events.json").write_text(json.dumps({"camera": "Yard", "date": "2026-12-30", "clips": ["c"], "events": []}))
(out / "visits.json").write_text(json.dumps({"visits": [visit]}))
(out / "run.json").write_text(json.dumps({"seconds": 3600.0, "paused": [[5.0, 9.0]]}))
'''
SCENE = {"places": [{"name": "bay", "type": "area", "polygon": [[0, 0], [9, 0], [9, 9]]}], "rules": []}


@pytest.fixture
def work(tmp_path, monkeypatch):
    monkeypatch.setattr("scenelog.runner.LOOK_S", 0.02)
    (tmp_path / "fake.py").write_text(FAKE)
    store = Store(tmp_path / "s.db")
    cam = store.camera("Yard", SCENE)
    runners = []

    def new():
        r = Runner(tmp_path / "s.db", tmp_path / "work", tmp_path / "fake.py")
        runners.append(r)
        r.start()
        return r

    yield store, (lambda video: store.add_job(cam, SCENE, video, "2026-12-30 09:00:00")), new, tmp_path / "work"
    for r in runners:
        r.close()
    store.close()


def until(test, limit=10.0):
    t = time.time()
    while not test():
        assert time.time() - t < limit, "took too long"
        time.sleep(0.02)


def state(store, job):
    return next(j for j in store.jobs() if j["id"] == job)


def test_a_video_in_line_ends_up_in_the_diary(work):
    store, add, new, _ = work
    first, second = add("a_0_.mov"), add("b_0_.mov")
    new()
    until(lambda: state(store, second)["state"] == "done")
    assert state(store, first)["state"] == "done" and state(store, first)["done"] == 3
    (e,) = store.diary("Yard", "2026-12-30")
    assert (e["kind"], e["arrival_seen"], e["leaving_seen"]) == ("visit", 1, 0)
    (r,) = store.recordings("Yard", "2026-12-30")
    assert (r["start_s"], r["end_s"], r["sources"][0]["paused"]) == (32400.0, 36000.0, [[5.0, 9.0]])
    assert store.moment(e["id"])["t"] == 100.0


def test_drawing_again_reuses_what_was_seen_unless_the_file_was_replaced(work, tmp_path):
    from scenelog.runner import already_read

    store, _, new, folder = work
    video, scene = tmp_path / "a_0_.mov", SCENE | {"home_view": "home.npy"}
    video.write_bytes(b"first")
    cam = store.camera("Yard", scene)
    one = store.add_job(cam, scene, str(video), "2026-12-30 09:00:00")
    new()
    until(lambda: state(store, one)["state"] == "done")
    (folder / f"video-{one}/dets").mkdir()
    (folder / f"video-{one}/dets/part-000.npz").write_bytes(b"seen")
    assert already_read(store, folder, str(video))["id"] == one
    two = store.add_job(cam, scene, str(video), "2026-12-30 10:00:00")  # drawn again, and the start time put right
    until(lambda: state(store, two)["state"] == "done")
    assert (folder / f"video-{two}/dets/part-000.npz").read_bytes() == b"seen"
    assert [r["start_s"] for r in store.recordings("Yard", "2026-12-30")] == [36000.0]
    video.write_bytes(b"another video")
    assert already_read(store, folder, str(video)) is None


def test_pause_keeps_finished_parts_and_carry_on_does_only_the_rest(work):
    store, add, new, folder = work
    job = add("a_0.3_.mov")
    r = new()
    until(lambda: state(store, job)["done"] >= 1)
    r.pause(store, job)
    kept = state(store, job)["done"]
    time.sleep(0.5)
    assert state(store, job)["state"] == "paused" and state(store, job)["done"] == kept < 3
    r.carry_on(store, job)
    until(lambda: state(store, job)["state"] == "done")
    assert (folder / f"video-{job}/order").read_text() == "012"  # no part read twice


def test_closing_the_app_carries_on_next_time(work):
    store, add, new, folder = work
    job = add("a_0.3_.mov")
    r = new()
    until(lambda: state(store, job)["done"] >= 1)
    r.close()
    assert state(store, job)["state"] == "running"  # as it was when the app went away
    new()
    until(lambda: state(store, job)["state"] == "done")
    assert (folder / f"video-{job}/order").read_text() == "012"


def test_a_failed_video_says_so_and_does_not_block_the_next(work):
    store, add, new, _ = work
    bad, good = add("bad.mov"), add("a_0_.mov")
    new()
    until(lambda: state(store, good)["state"] == "done")
    assert state(store, bad)["state"] == "failed" and "error" in state(store, bad)["note"]
    assert json.dumps(state(store, bad)["scene"])  # the drawing is kept to try again


def test_a_reader_that_cannot_start_is_reported_and_the_line_moves_on(work, monkeypatch):
    store, add, new, _ = work
    first, second = add("a_0_.mov"), add("b_0_.mov")
    import scenelog.runner as runner
    real, calls = runner.subprocess.Popen, []

    def popen(cmd, *a, **k):
        if "-I" in cmd and not calls:
            calls.append(1)
            raise OSError("no room")
        return real(cmd, *a, **k)

    monkeypatch.setattr(runner.subprocess, "Popen", popen)
    new()
    until(lambda: state(store, second)["state"] == "done")
    assert state(store, first)["state"] == "failed" and "no room" in state(store, first)["note"]


def test_a_video_taken_out_of_the_line_leaves_nothing_behind(work):
    store, add, new, folder = work
    job = add("a_0.3_.mov")
    r = new()
    until(lambda: state(store, job)["done"] >= 1)
    r.remove(store, job)  # still being read: nothing happens
    assert state(store, job)
    r.pause(store, job)
    until(lambda: r._job is None)
    r.remove(store, job)
    assert store.jobs() == [] and not (folder / f"video-{job}").exists()
