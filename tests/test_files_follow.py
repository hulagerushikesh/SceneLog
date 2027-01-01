"""One vehicle over several files of a recorder: the files that follow each other are one recording in the diary."""
import datetime as dt
import json
import re
import subprocess
from pathlib import Path

import pytest

from scenelog.remember import remember_run
from scenelog.runner import Runner
from scenelog.scene import write_log
from scenelog.store import Store

DAY, NINE, HOUR = "2026-12-20", 9 * 3600.0, 3600.0
SPOT, OTHER = [300.0, 300.0, 500.0, 400.0], [900.0, 300.0, 1100.0, 400.0]
SCENE = {"camera": "Yard", "size": [1280, 720], "rules": [{"id": "long_1", "name": "In bay over 10 minutes", "type": "stay_longer", "minutes": 10, "place": "bay"}],
         "places": [{"name": "bay", "type": "area", "polygon": [[0, 0], [1280, 0], [1280, 720], [0, 720]], "look_for": ["vehicle"]},
                    {"name": "gate", "type": "line", "line": [[0, 500], [1280, 500]], "in_point": [600, 600], "look_for": ["vehicle"]}]}


def stand(a, b, came=True, went=True, box=SPOT, n=1):
    return {"type": "area", "event": "stand", "kind": "vehicle", "time_s": a, "start": a, "end": b, "came": came, "went": went,
            "track_ids": [n], "box": box, "end_box": box}


def cross(t, n=7):
    return {"place": "gate", "type": "line", "event": "cross", "kind": "vehicle", "time_s": t, "dir": "in", "dir_word": "in", "track_ids": [n], "box": SPOT}


@pytest.fixture
def yard(tmp_path):
    store, runner = Store(tmp_path / "s.db"), Runner(tmp_path / "s.db", tmp_path / "work", tmp_path / "none.py")
    store.camera("Yard", SCENE)

    def line_up(name, start, scene=SCENE):
        t = dt.datetime.fromisoformat(DAY) + dt.timedelta(seconds=start)
        return store.add_job(store.camera("Yard", scene), scene | {"home_view": f"{name}.npy"}, f"/in/{name}.dav", t.isoformat(sep=" "))

    def read(job, events=(), seconds=HOUR, old=False):
        """What ``phone_run.py`` leaves when a file is read, and what the app does with it."""
        job = next(j for j in store.jobs() if j["id"] == job)
        out, t = tmp_path / "work" / f"video-{job['id']}", dt.datetime.fromisoformat(job["started"])
        out.mkdir(exist_ok=True)
        label = f"{t.date()}.phone.{job['video'][4:-4]}"
        events, a = [e | {"clip": label} for e in events], t.hour * 3600 + t.minute * 60.0 + t.second
        if not old:
            (out / "events.json").write_text(json.dumps({"clip": label, "events": events}))
        write_log(job["scene"], "scene.json", t.date().isoformat(), [label], [(a, a + seconds, events)], out, (1280, 720))
        (out / "run.json").write_text(json.dumps({"seconds": seconds, "paused": []}))
        runner._remember(store, job, out)
        store.update_job(job["id"], state="done")
        return out

    yield store, line_up, read, runner
    store.close()


def lines(store, day=DAY):
    return [(e["place"], round(e["start_s"] - NINE), round(e["end_s"] - NINE) if e["end_s"] else None, e["arrival_seen"], e["leaving_seen"])
            for e in sorted(store.diary("Yard", day), key=lambda e: (e["start_s"], e["place"]))]


def rows(store):
    return {t: [tuple(r)[:-1] if t == "recordings" else tuple(r) for r in store.db.execute(f"SELECT * FROM {t} ORDER BY id")] for t in ("recordings", "entries", "alerts")}


def test_one_file_is_written_as_it_always_was(yard, tmp_path):
    store, line_up, read, _ = yard
    job = line_up("a", NINE)
    out = read(job, [stand(100, 1900), stand(3000, HOUR, went=False, box=OTHER), cross(90)])
    plain = Store(tmp_path / "plain.db")
    plain.camera("Yard", SCENE)
    remember_run(plain, out, SCENE, "Yard", sources=[{"start_s": NINE, "end_s": NINE + HOUR, "paused": [], "video": "/in/a.dav", "dets": str((out / "dets.npz").resolve())}])
    assert rows(store) == rows(plain) and len(rows(store)["entries"]) == 3
    plain.close()


def test_a_vehicle_that_stays_over_two_borders_is_one_line_and_keeps_what_people_did(yard):
    store, line_up, read, _ = yard
    a, b, c = (line_up(n, NINE + i * HOUR) for i, n in enumerate("abc"))
    read(a, [stand(3300, HOUR, went=False), cross(50)])
    (e,) = [e for e in store.diary("Yard", DAY) if e["kind"] == "visit"]
    assert not store.alerts("Yard", DAY)  # five minutes so far
    store.correct(e["id"], "start_s", NINE + 3290, "You")
    read(b, [stand(0, HOUR, came=False, went=False)])
    (alert,) = store.alerts("Yard", DAY)
    assert alert["s"] == NINE + 3900
    store.click([alert["id"]], True, "You")
    read(c, [stand(0, 600, came=False), cross(700)])
    assert lines(store) == [("gate", 50, None, None, None), ("bay", 3290, 2 * 3600 + 600, 1, 1), ("gate", 7900, None, None, None)]
    (now,) = [e for e in store.diary("Yard", DAY) if e["kind"] == "visit"]
    (same,) = store.alerts("Yard", DAY)
    assert now["id"] == e["id"] and now["corrected_by"] == "You" and same["id"] == alert["id"]
    assert store.db.execute("SELECT alert_id FROM clicks").fetchall()[0][0] == alert["id"]
    (r,) = store.recordings("Yard", DAY)
    assert [s["video"] for s in r["sources"]] == ["/in/a.dav", "/in/b.dav", "/in/c.dav"] and r["end_s"] == NINE + 3 * HOUR
    assert store.moment(now["id"], end=True)["video"] == "/in/c.dav"  # its leaving is shown from the file it is in


def test_what_people_did_stays_with_its_own_vehicle(yard):
    """Several vehicles are there from the first picture on, so their lines all start at the same moment."""
    store, line_up, read, _ = yard
    a, b = line_up("a", NINE), line_up("b", NINE + HOUR)
    spots = [[100.0 + 200 * i, 300.0, 250.0 + 200 * i, 400.0] for i in range(5)]
    read(a, [stand(0.4, HOUR, came=False, went=False, box=s, n=i) for i, s in enumerate(spots)])
    of = {tuple(e["detail"]["box"]): e for e in store.diary("Yard", DAY)}
    store.correct(of[tuple(spots[1])]["id"], "start_s", NINE + 10, "You")
    store.correct(of[tuple(spots[3])]["id"], "removed", True, "You")
    (alert,) = [a for a in store.alerts("Yard", DAY) if a["entry_id"] == of[tuple(spots[2])]["id"]]
    store.click([alert["id"]], True, "You")
    read(b, [stand(0.4, HOUR, came=False, went=False, box=s, n=i) for i, s in enumerate(spots) if i != 3] + [stand(0.4, 900, came=False, box=spots[3], n=9)])
    now = {tuple(e["detail"]["box"]): e for e in store.diary("Yard", DAY, with_removed=True)}
    assert {k: e["id"] for k, e in now.items()} == {k: e["id"] for k, e in of.items()}
    assert [e["start_s"] - NINE for e in now.values() if e["corrected_by"]] and now[tuple(spots[1])]["start_s"] == NINE + 10
    assert len(now) == 5 and len(store.diary("Yard", DAY)) == 4 and tuple(spots[3]) not in {tuple(e["detail"]["box"]) for e in store.diary("Yard", DAY)}
    assert store.db.execute("SELECT alert_id FROM clicks").fetchone()[0] == alert["id"] and len(store.db.execute("SELECT id FROM clicks").fetchall()) == 1


def did(store, e, what):
    if what == "answered":
        store.click([next(a["id"] for a in store.alerts("Yard", DAY) if a["entry_id"] == e["id"])], False, "You")
    else:
        store.correct(e["id"], what, {"removed": True, "start_s": e["start_s"] + 100, "end_s": e["end_s"] - 100}[what], "You")


@pytest.mark.parametrize("what", ["removed", "start_s", "end_s", "answered"])
@pytest.mark.parametrize("middle", [False, True])
def test_what_people_did_goes_to_the_longer_line_when_an_earlier_file_comes_later(yard, what, middle):
    store, line_up, read, _ = yard
    if middle:
        read(line_up("z", NINE - HOUR), [stand(1000, HOUR, went=False)])
    late = NINE + HOUR
    read(line_up("b", late), [stand(0.4, 2000, came=False), stand(0.4, 2000, came=False, box=OTHER, n=2)])
    e = next(e for e in store.diary("Yard", DAY) if e["detail"]["box"] == SPOT and e["start_s"] > NINE)
    did(store, e, what)
    read(line_up("a", NINE), [stand(0 if middle else 1000, HOUR, came=not middle, went=False)])
    now = store.diary("Yard", DAY, with_removed=True)
    (joined,), (other,) = [[e for e in now if e["detail"]["box"] == b] for b in (SPOT, OTHER)]
    began = NINE - HOUR + 1000 if middle else NINE + 1000
    assert len(store.recordings("Yard", DAY)) == 1 and not other["corrected_by"] and joined["removed"] == (what == "removed")
    assert joined["start_s"] == (late + 100.4 if what == "start_s" else began) and joined["end_s"] == late + (1900 if what == "end_s" else 2000)
    assert [a["useful"] for a in store.alerts("Yard", DAY) if a["entry_id"] == joined["id"]] == [False if what == "answered" else None]
    while store.undo(joined["id"]):  # "Put back"
        pass
    (back,) = [e for e in store.diary("Yard", DAY) if e["detail"]["box"] == SPOT]
    assert (back["start_s"], back["end_s"], back["corrected_by"]) == (began, late + 2000, None)


def test_work_on_both_halves_is_not_lost_when_the_file_between_them_comes(yard):
    store, line_up, read, _ = yard
    read(line_up("a", NINE), [stand(1000, HOUR, went=False)])
    read(line_up("c", NINE + 2 * HOUR), [stand(0, 2000, came=False)])
    one, two = store.diary("Yard", DAY)
    did(store, one, "start_s")
    did(store, two, "end_s")
    did(store, two, "answered")
    read(line_up("b", NINE + HOUR), [stand(0, HOUR, came=False, went=False)])
    assert [(round(e["start_s"] - NINE), round(e["end_s"] - NINE)) for e in store.diary("Yard", DAY)] == [(1100, 9200), (7200, 9100)]
    assert [a["useful"] for a in store.alerts("Yard", DAY) if a["entry_id"] == one["id"]] == [False]


def test_another_vehicle_gets_nothing_of_what_people_did(yard):
    """Only the same spot at the same time is the same vehicle."""
    store, line_up, read, _ = yard
    read(line_up("b", NINE + HOUR), [stand(100, 2000), stand(2100, 3000, n=2)])
    for e in store.diary("Yard", DAY):
        store.correct(e["id"], "removed", True, "You")
    read(line_up("b", NINE + HOUR), [stand(2100, 3000, n=2)])
    read(line_up("a", NINE), [stand(1000, 3590), stand(1000, HOUR, went=False, box=OTHER, n=3)])
    assert lines(store) == [("bay", 1000, 3590, 1, 1), ("bay", 1000, 3600, 1, 0)]


@pytest.mark.parametrize("gap, one", [(0, True), (9, True), (10, True), (11, False), (59, False), (700, False), (-30, True), (-60, True), (-61, False)])
def test_how_far_apart_files_may_be(yard, gap, one):
    store, line_up, read, _ = yard
    a, b = line_up("a", NINE), line_up("b", NINE + HOUR + gap)
    read(a, [stand(3000, HOUR, went=False), cross(3595)])
    seen_twice = [cross(25, 8)] if gap == -30 else []  # the same crossing, in the 30 seconds that both files show
    read(b, [stand(0, 900, came=False), cross(200), *seen_twice])
    got = [x for x in lines(store) if x[0] == "bay"]
    assert got == ([("bay", 3000, 3600 + gap + 900, 1, 1)] if one else [("bay", 3000, 3600, 1, 0), ("bay", 3600 + gap, 4500 + gap, 0, 1)])
    assert [x[1] for x in lines(store) if x[0] == "gate"] == [3595, 3800 + gap] and len(store.recordings("Yard", DAY)) == (1 if one else 2)


def test_another_vehicle_in_the_same_spot_is_another_line(yard):
    store, line_up, read, _ = yard
    a, b = line_up("a", NINE), line_up("b", NINE + HOUR)
    read(a, [stand(3000, 3590)])
    read(b, [stand(20, 900, n=2)])
    assert lines(store) == [("bay", 3000, 3590, 1, 1), ("bay", 3620, 4500, 1, 1)]


def test_only_files_of_one_day_with_one_drawing_are_put_together(yard):
    store, line_up, read, _ = yard
    drawn = SCENE | {"rules": []}
    a, b, c = line_up("a", NINE), line_up("b", NINE + HOUR, drawn), line_up("c", NINE + 2 * HOUR)
    for j in (a, b, c):
        read(j, [stand(0, HOUR, came=False, went=False)])
    late, next_day = line_up("d", 23 * HOUR), line_up("e", 24 * HOUR)
    read(late, [stand(0, HOUR, came=False, went=False)])
    read(next_day, [stand(0, HOUR, came=False, went=False)])
    assert len(store.recordings("Yard", DAY)) == 4 and len(store.recordings("Yard", "2026-12-21")) == 1


def test_a_file_read_before_this_stands_by_itself(yard):
    store, line_up, read, _ = yard
    a, b = line_up("a", NINE), line_up("b", NINE + HOUR)
    read(a, [stand(3000, HOUR, went=False)], old=True)
    read(b, [stand(0, 900, came=False)])
    assert len(store.recordings("Yard", DAY)) == 2


def test_a_file_that_stops_early_leaves_its_gap(yard):
    store, line_up, read, _ = yard
    a, b = line_up("a", NINE), line_up("b", NINE + HOUR)
    read(a, [stand(100, 1800, went=False)], seconds=1800)
    read(b, [stand(0, 900, came=False)])
    assert [(r["start_s"], r["end_s"]) for r in store.recordings("Yard", DAY)] == [(NINE, NINE + 1800), (NINE + HOUR, NINE + 2 * HOUR)]


def test_the_file_in_the_middle_comes_last(yard):
    store, line_up, read, _ = yard
    a, b, c = (line_up(n, NINE + i * HOUR) for i, n in enumerate("abc"))
    read(a, [stand(3000, HOUR, went=False)])
    read(c, [stand(0, 600, came=False), stand(1000, 2000, box=OTHER, n=3)])
    by_hand = store.add_by_hand(store.recordings("Yard", DAY)[1]["id"], "You", "bay", "visit", NINE + 2 * HOUR + 2500, end_s=NINE + 2 * HOUR + 2600)
    other = next(e for e in store.diary("Yard", DAY) if e["start_s"] == NINE + 2 * HOUR + 1000)
    store.correct(other["id"], "end_s", NINE + 2 * HOUR + 1999, "You")
    assert len(store.recordings("Yard", DAY)) == 2
    read(b, [stand(0, HOUR, came=False, went=False)])
    (r,) = store.recordings("Yard", DAY)
    assert lines(store) == [("bay", 3000, 7800, 1, 1), ("bay", 8200, 9199, 1, 1), ("bay", 9700, 9800, 1, 1)]
    assert {e["id"] for e in store.diary("Yard", DAY)} >= {by_hand, other["id"]}


def test_a_new_drawing_for_all_files_is_written_when_the_last_is_read(yard):
    store, line_up, read, runner = yard
    seen = {"a": [stand(3000, HOUR, went=False), cross(50)], "b": [stand(0, HOUR, came=False, went=False)], "c": [stand(0, 600, came=False)]}
    for i, n in enumerate("abc"):
        read(line_up(n, NINE + i * HOUR), seen[n])
    before = rows(store)
    (bay,) = [e for e in store.diary("Yard", DAY) if e["kind"] == "visit"]
    store.correct(bay["id"], "end_s", NINE + 7700, "You")
    drawn = SCENE | {"rules": [SCENE["rules"][0] | {"minutes": 30, "name": "In bay over 30 minutes"}]}
    again = {n: line_up(n, NINE + i * HOUR, drawn) for i, n in enumerate("abc")}
    read(again["a"], seen["a"])
    read(again["b"], seen["b"])
    assert rows(store) == before  # as it was, until all three are there
    read(again["c"], seen["c"])
    assert lines(store) == [("gate", 50, None, None, None), ("bay", 3000, 7700, 1, 1)] and len(store.recordings("Yard", DAY)) == 1
    assert [a["name"] for a in store.alerts("Yard", DAY)] == ["In bay over 30 minutes"]


def test_a_new_drawing_for_one_file_takes_it_out_and_loses_nothing(yard):
    store, line_up, read, runner = yard
    for i, n in enumerate("abc"):
        read(line_up(n, NINE + i * HOUR), [stand(1000 + i, 2000), cross(50)])
    last = next(e for e in store.diary("Yard", DAY) if e["start_s"] == NINE + 2 * HOUR + 1002)
    (alert,) = [a for a in store.alerts("Yard", DAY) if a["entry_id"] == last["id"]]
    store.click([alert["id"]], False, "You")
    drawn = SCENE | {"rules": []}
    read(line_up("b", NINE + HOUR, drawn), [stand(1001, 2000), cross(50)])
    assert [len(r["sources"]) for r in store.recordings("Yard", DAY)] == [1, 1, 1] and len(lines(store)) == 6
    assert len(store.alerts("Yard", DAY)) == 2 and store.db.execute("SELECT count(*) FROM clicks").fetchone()[0] == 1


def test_a_removed_line_goes_to_the_side_it_is_on_when_a_recording_is_split(yard):
    store, line_up, read, _ = yard
    for i, n in enumerate("abc"):
        read(line_up(n, NINE + i * HOUR), [stand(0.4, 1500, came=False, box=OTHER)])
    last = max(store.diary("Yard", DAY), key=lambda e: e["start_s"])
    store.correct(last["id"], "removed", True, "You")
    read(line_up("b", NINE + HOUR, SCENE | {"rules": []}), [stand(0.4, 1500, came=False, box=OTHER)])
    now = store.diary("Yard", DAY, with_removed=True)
    assert [(round(e["start_s"] - NINE), e["removed"]) for e in now] == [(0, False), (HOUR, False), (2 * HOUR, True)]
    assert now[2]["recording_id"] == max(store.recordings("Yard", DAY), key=lambda r: r["start_s"])["id"]


@pytest.mark.parametrize("bad", ["a", "b", "c"])
def test_the_others_do_not_wait_for_a_file_that_fails(yard, bad):
    store, line_up, read, runner = yard
    for i, n in enumerate("abc"):
        read(line_up(n, NINE + i * HOUR), [stand(1000, 2000)])
    jobs = {n: line_up(n, NINE + i * HOUR, SCENE | {"rules": []}) for i, n in enumerate("abc")}
    for n, j in jobs.items():
        if n == bad:
            runner._read(store, next(x for x in store.jobs() if x["id"] == j))  # there is no reader here, so it stops with an error
        else:
            read(j, [stand(1000, 2000)])
    assert [j["state"] for j in store.jobs() if j["id"] == jobs[bad]] == ["failed"]
    (alert,) = store.alerts("Yard", DAY)  # the new drawing has no alerts; the one that failed keeps its old line
    assert alert["s"] == NINE + "abc".index(bad) * HOUR + 1600 and len(lines(store)) == 3
    read(jobs[bad], [stand(1000, 2000)])  # carried on, and now it works
    assert not store.alerts("Yard", DAY) and len(lines(store)) == 3 and len(store.recordings("Yard", DAY)) == 1


def test_the_others_do_not_wait_for_a_file_that_is_taken_out_of_the_line(yard):
    store, line_up, read, runner = yard
    for i, n in enumerate("ab"):
        read(line_up(n, NINE + i * HOUR), [stand(1000, 2000)])
    drawn = SCENE | {"rules": []}
    a, b = line_up("a", NINE, drawn), line_up("b", NINE + HOUR, drawn)
    read(a, [stand(1000, 2000)])
    assert len(store.alerts("Yard", DAY)) == 2
    runner.remove(store, b)
    assert len(store.alerts("Yard", DAY)) == 1 and len(store.recordings("Yard", DAY)) == 2 and len(lines(store)) == 2


def test_lines_outlive_their_deleted_videos(yard):
    """Of a day whose videos were deleted after the chosen days, one is added again."""
    store, line_up, read, _ = yard
    for i, n in enumerate("ab"):
        read(line_up(n, NINE + i * HOUR), [stand(1000, 2000)])
    (r,) = store.recordings("Yard", DAY)
    store.db.execute("UPDATE recordings SET sources = ?", (json.dumps([{k: v for k, v in s.items() if k not in ("video", "dets")} for s in r["sources"]]),))
    store.db.execute("DELETE FROM jobs")
    for i, n in enumerate("ab"):
        with pytest.raises(ValueError, match="in the diary already"):
            read(line_up(n, NINE + i * HOUR), [stand(1000, 2000)])
    assert len(lines(store)) == 2


def test_the_days_for_keeping_video_go_for_all_files_together(yard, tmp_path):
    from scenelog.keep import Folders, due

    store, line_up, read, _ = yard
    for i, n in enumerate("abc"):
        read(line_up(n, NINE + i * HOUR), [stand(1000, 2000)])
    folders = Folders(tmp_path / "in", tmp_path / "pics", tmp_path / "work")
    later = dt.datetime.now() + dt.timedelta(days=8)
    plan = due(store, {"video_days": 7, "line_days": None}, folders, later)
    assert len(plan["video"]) == 1 and sorted(d.name for d in plan["runs"]) == ["video-1", "video-2", "video-3"]
    line_up("c", NINE + 2 * HOUR)  # one of them is in line again: nothing of them is deleted now
    assert not due(store, {"video_days": 7, "line_days": None}, folders, later)["video"]


def test_a_changed_drawing_goes_to_all_files_of_the_recording():
    """In the page: the video a new drawing starts from, with those before and after it, each read once however often it was."""
    page = (Path(__file__).resolve().parents[1] / "src/scenelog/app_page.html").read_text()
    code = re.search(r"^function neighbours.*?^}", page, re.S | re.M)[0]
    jobs = [{"video": f"{n}.dav", "started": f"2026-12-20 {t}"} for n, t in
            (("b", "10:00:03"), ("z", "15:00:00"), ("c", "11:00:13"), ("d", "12:00:24"), ("a", "09:00:00"), ("gone", "12:00:00"), ("a", "07:00:00"))]
    there = [{"name": f"{n}.dav", "seconds": 3600} for n in "abcdz"]
    told = "".join(f"console.log(neighbours({{video:'{n}.dav'}}, jobs, there).map(v => v.name[0] + v.started.slice(10)).join());" for n in "bz")
    r = subprocess.run(["node", "-e", f"const utc = t => Date.parse(`${{t}}Z`), jobs = {json.dumps(jobs)}, there = {json.dumps(there)};{code}{told}"], capture_output=True, text=True)
    assert r.stdout.split() == ["aT09:00:00,bT10:00:03,cT11:00:13", "zT15:00:00"], r.stderr
