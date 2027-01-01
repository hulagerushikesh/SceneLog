import http.client
import io
import json
import re
import shutil
import subprocess
import threading

import cv2
import numpy as np
import pytest

from scenelog import access
from scenelog.app import PAGE, Pictures, Problem, clip_moment, day, file_name, make_server, missed_some, time_word
from scenelog.keep import _pictures_of
from scenelog.media import near_path
from scenelog.store import Store


PASSWORD, OTHER = "four green mango trees", "seven slow yellow buses"
DAY = "/api/day?camera=Yard&date=2026-12-24"
MINE = {"X-SceneLog": "1"}


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(access, "_N", 2 ** 10)  # quick fingerprints; the real ones are tested in test_access
    path = tmp_path / "scenelog.db"
    s = Store(path)
    rec = s.recording(s.camera("Yard", {"places": [{"name": "bay", "type": "area", "polygon": [[0, 0], [9, 0], [9, 9]]}]}),
                      "2026-12-24", 36000.0, 39600.0, [{"name": "a", "start_s": 36000.0, "end_s": 39600.0, "paused": [[-1.0, 5.0]], "unseen": [[60.0, 90.0]]}])
    s.save_entries(rec, [{"place": "bay", "kind": "visit", "what": "vehicle", "start_s": 36100.0, "end_s": 37000.0,
                          "arrival_seen": True, "leaving_seen": False, "detail": {"box": [1, 2, 3, 4]},
                          "alerts": [{"rule": "long", "name": "Stayed long", "s": 36700.0}]}])
    s.close()
    server = make_server(path, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    jar = {}

    def ask(method, url, body=None, **headers):
        if jar:
            headers.setdefault("Cookie", jar["Cookie"])
        c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        c.request(method, url, json.dumps(body) if body is not None else None, headers)
        r = c.getresponse()
        data = r.read()
        if "Set-Cookie" in r.headers:
            jar["Cookie"] = r.headers["Set-Cookie"].split(";")[0]
        return r, json.loads(data) if data and r.headers["Content-Type"] == "application/json" else data

    ask("POST", "/api/first", {"name": "Asha", "password": PASSWORD}, **MINE)
    yield ask
    server.shutdown()
    server.server_close()


def test_a_day_has_its_lines_alerts_and_watched_time(app):
    _, d = app("GET", DAY)
    (e,) = d["entries"]
    assert (e["start_s"], e["arrival_seen"], e["leaving_seen"], e["alerts"], e["picture"]) == (36100.0, 1, 0, ["Stayed long"], False)
    assert d["covered"] == [[36000.0, 39600.0]] and d["paused"] == [[36000.0, 36005.0]] and d["unseen"] == [[36060.0, 36090.0]]


def with_video(tmp_path, video="yard.mp4"):
    """The line of the app's diary gets a video that is said to be there."""
    s = Store(tmp_path / "scenelog.db")
    with s.db:
        s.db.execute("UPDATE recordings SET sources = ?", (json.dumps([
            {"name": "a", "start_s": 36000.0, "end_s": 39600.0, "video": video and str(tmp_path / video), "dets": "yard.npz"}]),))
    s.close()


def test_the_day_says_which_clips_to_watch(app, tmp_path):
    d = app("GET", DAY)[1]
    assert (d["live"], d["film"]["clips"], d["film"]["video"]) == (False, [], False)  # no video is kept
    assert app("GET", "/api/cameras")[1][0]["newest"]["clips"] == 0
    with_video(tmp_path)
    d = app("GET", DAY)[1]
    e, a = d["entries"][0], d["alerts"][0]
    assert d["film"] == {"clips": [{"entry": e["id"], "end": False, "from": 3.0, "to": 10.0,
                                    "moments": [{"entry": e["id"], "end": False, "alerts": [a["id"]], "at": 4.0}]}],
                         "seconds": 7.0, "video": True, "missed": True,
                         "counts": {"moves": 1, "crossings": 0, "stops": 0, "still": 0, "all_along": True, "alerts": 1, "by_hand": False}}
    assert app("GET", "/api/cameras")[1][0]["newest"]["clips"] == 1


def test_all_along_means_the_whole_day_not_one_stretch_of_video(tmp_path):
    s = Store(tmp_path / "scenelog.db")
    cam = s.camera("Yard", {"places": [{"name": "bay", "type": "area"}]})
    for a, b in ((36000.0, 36600.0), (43200.0, 43800.0)):
        s.save_entries(s.recording(cam, "2026-12-24", a, b, [{"name": str(a), "start_s": a, "end_s": b}]),
                       [{"place": "bay", "kind": "visit", "what": "vehicle", "start_s": a, "end_s": b, "arrival_seen": False, "leaving_seen": False}])
        d = day(s, "Yard", "2026-12-24")
        assert d["film"]["counts"]["all_along"] is (a == 36000.0)  # true while that was all the video there was
    s.close()


def test_the_check_on_vehicles_is_not_said_of_people():
    area, line = {"type": "area", "look_for": ["vehicle"]}, {"type": "line", "look_for": ["vehicle"]}
    e = {"kind": "visit", "what": "person", "removed": False}
    assert missed_some([area], []) and missed_some([area], [e | {"what": "vehicle"}, e]) and missed_some([{"type": "area"}], [])
    assert not missed_some([line], []) and not missed_some([area | {"look_for": ["person"]}], [e])
    assert not missed_some([area | {"look_for": ["person", "vehicle"]}], [e, e | {"what": "vehicle", "kind": "crossing"}])


def test_a_clip_of_a_slow_video_gets_a_name_of_its_own(tmp_path, monkeypatch):
    made = []
    monkeypatch.setattr("scenelog.media.write_clip", lambda cap, fps, t0, t1, people, shapes, out, marks: (made.append(fps), out.write_bytes(b"new")))
    monkeypatch.setattr("scenelog.app.Pictures._people", lambda self, dets: None)
    p = Pictures(tmp_path / "pictures")
    for fps in (5, 10, 25):
        out = cv2.VideoWriter(str(tmp_path / f"v{fps}.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps, (64, 48))
        for _ in range(10):
            out.write(np.zeros((48, 64, 3), np.uint8))
        out.release()
        (p.folder / f"v{fps}_100_1-2-3-4.mp4").write_bytes(b"kept")  # made before clips of slow videos ran in real time
        m = {"video": str(tmp_path / f"v{fps}.mp4"), "dets": "x", "t": 1.0, "box": [1, 2, 3, 4], "shapes": []}
        assert p.get(lambda m=m: m, "mp4")[0] == p.get(lambda m=m: m, "mp4")[0] == b"new"  # it was also cut by an older rule
        assert len(_pictures_of(m["video"], p.folder)) == (2 if fps == 5 else 1)  # and it is still deleted with its video
    assert made == [5, 10, 25]


@pytest.fixture
def bay(tmp_path):
    """Three vehicles and a person within one clip, and a vehicle in the next video."""
    s = Store(tmp_path / "bay.db")
    files = [{"name": n, "start_s": a, "end_s": a + 100.0, "video": str(tmp_path / f"{n}.mp4"), "dets": "x"} for n, a in (("one", 100.0), ("two", 201.0))]
    rec = s.recording(s.camera("Bay", {"places": []}), "2026-12-24", 100.0, 301.0, files)
    s.save_entries(rec, [{"place": "bay", "kind": "visit", "what": what, "start_s": start, "end_s": end, "arrival_seen": True, "leaving_seen": True,
                          "detail": {"box": [i, 2, 3, 4], "end_box": [i, 9, 9, 9]}}
                         for i, (start, end, what) in enumerate((
                             (150.0, 153.0, "vehicle"), (152.0, 190.0, "vehicle"), (153.0, None, "person"), (156.5, None, "vehicle"), (202.0, None, "vehicle")), 1)])
    yield s
    s.close()


def drawn(store, line, named="", end=False):
    return [(x["t"], x["box"][0], x["number"]) for x in clip_moment(store, line, end, named)["marks"]]


def test_a_clip_marks_the_vehicle_it_is_about(bay):
    assert drawn(bay, 1) == [(50.0, 1, "")] and drawn(bay, 1, end=True) == [(53.0, 1, "")]
    assert drawn(bay, 3) == []  # a person is not marked
    bay.correct(1, "start_s", 170.0, "Asha")
    assert drawn(bay, 1) == [(50.0, 1, "")]  # the time SceneLog wrote, like the clip itself
    mine = bay.add_by_hand(1, "Asha", "bay", "visit", 150.0, what="vehicle")
    assert clip_moment(bay, mine, False) is None and clip_moment(bay, 999, False) is None


def test_a_clip_for_two_moments_marks_both_with_the_numbers_of_the_caption(bay):
    assert drawn(bay, 2, "1-start,2-start") == [(50.0, 1, "1"), (52.0, 2, "2")]
    assert drawn(bay, 2, "2-start,1-start") == drawn(bay, 2, "1-end,2-start,x,999-start,1-start,3-start,2-start") == drawn(bay, 2, "1-start,2-start")  # one set of moments, one clip
    assert drawn(bay, 1, "1-start,1-end,2-start") == [(50.0, 1, "1"), (52.0, 2, "2")]  # one vehicle, one number
    assert drawn(bay, 3, "1-start") == [(50.0, 1, "")]  # a person's clip in which one vehicle comes as well
    assert drawn(bay, 1, "3-start") == [(50.0, 1, "")] and drawn(bay, 3, "3-start") == []  # with nothing left it is the clip of its own line


@pytest.mark.parametrize("odd", ["", ",", "x", "1", "1-begin", "-1-start", "1-start.mp4", "../1-start", "999-start", "5-start", "2-end", "4-end", "9" * 400 + "-start", "٣-start"])
def test_what_does_not_belong_in_the_clip_is_ignored(bay, odd):
    assert drawn(bay, 1, odd) == [(50.0, 1, "")]
    assert drawn(bay, 1, f"{odd},1-start,2-start") == [(50.0, 1, "1"), (52.0, 2, "2")]  # and takes no number
    assert clip_moment(bay, 1, False, "1-start,2-start")["as_asked"] and not clip_moment(bay, 1, False, "1-start,999-start")["as_asked"]


def test_at_most_four_vehicles_are_marked_and_two_at_once_go_by_their_line(bay):
    rec = bay.db.execute("SELECT id FROM recordings").fetchone()[0]
    bay.save_entries(rec, [{"place": "bay", "kind": "visit", "what": "vehicle", "start_s": s, "detail": {"box": [i, 2, 3, 4]}}
                           for i, s in enumerate((150.0, 151.0, 151.0, 152.0, 153.0, 154.0), 1)])
    ids = [e["id"] for e in bay.diary()]
    assert drawn(bay, ids[0], ",".join(f"{i}-start" for i in reversed(ids))) == [(50.0, 1, "1"), (51.0, 2, "2"), (51.0, 3, "3"), (52.0, 4, "4")]


def test_a_line_of_another_camera_and_a_removed_line_get_no_corners(bay):
    files = json.loads(bay.db.execute("SELECT sources FROM recordings").fetchone()[0])
    other = bay.recording(bay.camera("Gate", {"places": []}), "2026-12-24", 100.0, 301.0, files)  # a second camera made from the same video
    bay.save_entries(other, [{"place": "in", "kind": "crossing", "what": "vehicle", "start_s": 151.0, "detail": {"box": [7, 2, 3, 4]}}])
    (gate,) = [e["id"] for e in bay.diary("Gate")]
    assert drawn(bay, 1, f"1-start,{gate}-start") == [(50.0, 1, "")] and drawn(bay, gate) == [(51.0, 7, "")]
    bay.correct(2, "removed", True, "Asha")
    assert drawn(bay, 1, "1-start,2-start") == [(50.0, 1, "")]
    bay.undo(2)
    assert len(drawn(bay, 1, "1-start,2-start")) == 2


def test_marked_clips_have_names_of_their_own_that_are_deleted_with_their_video(tmp_path, monkeypatch):
    made = []
    monkeypatch.setattr("scenelog.media.write_clip", lambda cap, fps, t0, t1, people, shapes, out, marks: (made.append([n for _, n in marks]), out.write_bytes(b"new")))
    monkeypatch.setattr("scenelog.app.Pictures._people", lambda self, dets: None)
    monkeypatch.setattr("scenelog.app.follow", lambda *a: [])
    p, video = Pictures(tmp_path / "pictures"), tmp_path / "v_1.mp4"
    video.write_bytes(b"")
    one, two = {"t": 1.0, "box": [-1.5, 2, 3, 4], "number": ""}, {"t": 2.0, "box": [5, 6, 7, 8], "number": "2"}
    m = {"video": str(video), "dets": "x", "t": 1.0, "box": [-1.5, 2, 3, 4], "shapes": []}
    asked = [m | {"marks": k, "as_asked": True} for k in ([], [one], [one | {"number": "1"}, two], [two | {"number": "1"}, one | {"number": "2"}])]
    old = p.folder / "v_1_100_-1-2-3-4.mp4"
    old.write_bytes(b"old")
    assert [p.get(lambda a=a: a, "mp4")[0] for a in asked * 2] == [b"new"] * 8
    assert made == [[], [""], ["1", "2"], ["1", "2"]] and not old.exists()  # cut by an older rule: made again once, and then not kept twice
    assert len(_pictures_of(str(video), p.folder)) == len(list(p.folder.glob("*.mp4"))) == 4


def test_a_clip_or_picture_cut_by_an_older_rule_is_made_again_only_if_it_can_be(tmp_path, monkeypatch):
    """Clips of people, without marks, as well. One that cannot be made again is kept, and nothing says where it begins."""
    works = []

    def write(*a, out=None):
        if not works:
            raise OSError("cannot be read")
        for f in [out, *([near_path(out)] if out.suffix == ".jpg" else [])]:
            f.write_bytes(b"new")
        return True

    monkeypatch.setattr("scenelog.media.write_clip", lambda *a: write(out=a[6]))
    monkeypatch.setattr("scenelog.media.write_thumb", lambda *a: write(out=a[4]))
    monkeypatch.setattr("scenelog.app.Pictures._people", lambda self, dets: None)
    monkeypatch.setattr("scenelog.app.follow", lambda *a: [])
    p, video = Pictures(tmp_path / "pictures"), tmp_path / "v_1.mp4"
    m = {"video": str(video), "dets": "x", "t": 1.0, "box": [1, 2, 3, 4], "shapes": []}
    marked = m | {"as_asked": True, "marks": [{"t": 1.0, "box": [1, 2, 3, 4], "number": ""}]}
    asked = [(m, "jpg"), (m, "near.jpg"), (m | {"as_asked": True, "marks": []}, "mp4"), (marked, "mp4")]

    def got():
        out = [p.get(lambda a=a: dict(a), kind) for a, kind in asked]
        return [(data, bool(moment.get("older"))) for data, moment in out], [moment["as_asked"] for _, moment in out[2:]]

    video.write_bytes(b"")
    works.append(1)
    got()
    for f in list(p.folder.glob("*--1.*")):  # as the version before this one named them
        f.with_name(f.name.replace("--1.", ".")).write_bytes(b"old")
        f.unlink()
    assert len(_pictures_of(str(video), p.folder)) == 4
    works.clear()  # the video is there, but cannot be read
    assert got() == ([(b"old", True)] * 4, [True, True])
    video.unlink()
    assert got() == ([(b"old", True)] * 4, [True, True])
    video.write_bytes(b"")
    works.append(1)
    assert got() == got() == ([(b"new", False)] * 4, [True, True]) and len(_pictures_of(str(video), p.folder)) == 4
    assert all(f.read_bytes() == b"new" for f in _pictures_of(str(video), p.folder))


def test_when_the_video_is_gone_only_a_kept_clip_of_this_vehicle_alone_is_played(tmp_path, monkeypatch):
    monkeypatch.setattr("scenelog.media.write_clip", lambda cap, fps, t0, t1, people, shapes, out, marks: out.write_bytes(repr([n for _, n in marks]).encode()))
    monkeypatch.setattr("scenelog.app.Pictures._people", lambda self, dets: None)
    monkeypatch.setattr("scenelog.app.follow", lambda *a: [])
    p, video = Pictures(tmp_path / "pictures"), tmp_path / "v_1.mp4"
    video.write_bytes(b"")
    m = {"video": str(video), "dets": "x", "t": 1.0, "box": [1, 2, 3, 4], "shapes": []}
    one, two = {"t": 1.0, "box": [1, 2, 3, 4], "number": ""}, {"t": 2.0, "box": [5, 6, 7, 8], "number": "2"}

    def played(*marks):
        clip, moment = p.get(lambda: m | {"marks": list(marks), "as_asked": True}, "mp4")
        return clip, moment["as_asked"]

    shared, single = (one | {"number": "1"}, two), (one,)
    assert played(*shared) == (b"['1', '2']", True) and played(*single) == (b"['']", True)
    plain, slow = p.folder / "v_1_100_1-2-3-4.mp4", p.folder / "v_1_100_1-2-3-4-10.mp4"
    plain.write_bytes(b"old")
    slow.write_bytes(b"old and slow")
    (p.folder / "v_1_100_1-2-3-4-77.part.mp4").write_bytes(b"half a clip")
    (p.folder / "v_1_100_1-2-3-44.mp4").write_bytes(b"another vehicle")
    video.unlink()
    assert played(*shared) == (b"['1', '2']", True) and played(*single) == (b"['']", True)  # what was made stays there to be played
    asked = (one | {"number": "1"}, two | {"box": [9, 9, 9, 9]})  # never made
    seen = []
    for _ in range(3):
        seen.append(played(*asked))
        next(f for f in p.folder.glob("*.mp4") if f.read_bytes() == seen[-1][0]).unlink()
    assert seen == [(b"['']", False), (b"old and slow", False), (b"old", False)]
    assert played(*shared)[1]  # the clip of both is still there, but its corners may be on the other one
    with pytest.raises(Problem, match="no longer"):
        played(*asked)


def test_a_day_still_going_on_leaves_out_what_is_too_fresh(app, tmp_path, monkeypatch):
    monkeypatch.setattr("scenelog.app.is_live", lambda *a: True)
    with_video(tmp_path)
    assert app("GET", DAY)[1]["live"] and len(app("GET", DAY)[1]["film"]["clips"]) == 1
    s = Store(tmp_path / "scenelog.db")
    with s.db:
        s.db.execute("UPDATE recordings SET sources = replace(sources, '39600.0', '36150.0')")  # the video ends 50 seconds after the arrival
    s.close()
    d = app("GET", DAY)[1]
    assert d["film"]["clips"] == [] and d["film"]["video"]


def test_a_clip_shows_the_time_scenelog_wrote_also_after_a_correction(app, tmp_path):
    with_video(tmp_path)
    e = app("GET", DAY)[1]["entries"][0]
    app("POST", "/api/fix", {"entry": e["id"], "changes": {"start_s": 36102.0}}, **MINE)
    (c,) = app("GET", DAY)[1]["film"]["clips"]
    assert (c["from"], c["to"], c["moments"][0]["at"]) == (5.0, 10.0, 6.0)
    app("POST", "/api/fix", {"entry": e["id"], "changes": {"start_s": 36200.0}}, **MINE)
    assert app("GET", DAY)[1]["film"]["clips"] == []  # nothing of it can be seen in the clip


def test_making_the_next_clip_ready_sends_nothing_and_is_not_noted(app, tmp_path, monkeypatch):
    made = []

    def make(self, m, kind):
        made.append(kind)
        out = tmp_path / "clip.mp4"
        out.write_bytes(b"0123456789")
        return out

    monkeypatch.setattr("scenelog.app.Pictures._make", make)
    with_video(tmp_path)
    clip = f"/media/{app('GET', DAY)[1]['entries'][0]['id']}/start.mp4"

    def played():
        return [o["about"] for o in app("GET", "/api/privacy")[1]["opened"] if o["what"] == "Played a clip"]

    r, body = app("HEAD", clip)
    assert (r.status, body, made, played()) == (200, b"", ["mp4"], [])
    assert r.headers["X-Marks"] == "as asked" and app("HEAD", clip + "?show=999-start")[0].headers["X-Marks"] == "other"  # for the words under the clip
    del made[1:]
    r, body = app("GET", clip)
    assert (r.status, body, len(played())) == (200, b"0123456789", 1)


def test_a_saved_clip_is_the_one_on_the_screen_with_a_name_that_says_where_and_when(app, tmp_path, monkeypatch):
    (tmp_path / "clip.mp4").write_bytes(b"0123456789")
    monkeypatch.setattr("scenelog.app.Pictures._make", lambda self, m, kind: tmp_path / "clip.mp4")
    with_video(tmp_path)
    e = app("GET", DAY)[1]["entries"][0]
    clip = f"/media/{e['id']}/start.mp4?v=x"
    r, played = app("GET", clip)
    assert "Content-Disposition" not in r.headers
    r, saved = app("GET", clip + "&save=1")
    assert (saved, r.headers["Content-Disposition"]) == (played, 'attachment; filename="scenelog-Yard-2026-12-24-10-01-40-am.mp4"')
    assert file_name("mp4", "Yard", time_word("2026-12-24", 56453.0)) == {"Content-Disposition": 'attachment; filename="scenelog-Yard-2026-12-24-3-40-53-pm.mp4"'}
    assert time_word("2026-12-31", 86700.5) == "2027-01-01-12-05-00-am"  # filmed past midnight
    assert [o["what"] for o in app("GET", "/api/privacy")[1]["opened"]].count("Saved a clip") == 1  # who took one out is in the list
    # a corrected time does not rename what the clip shows
    app("POST", "/api/fix", {"entry": e["id"], "changes": {"start_s": e["start_s"] + 60}}, **MINE)
    assert "10-01-40-am.mp4" in app("GET", clip + "&save=1")[0].headers["Content-Disposition"]


def test_what_is_saved_is_what_was_opened_also_when_a_live_diary_went_on(tmp_path, monkeypatch):
    def make(self, m, kind):
        out = tmp_path / f"{m['t']}.mp4"
        out.write_bytes(str(m["t"]).encode())
        return out

    monkeypatch.setattr("scenelog.app.Pictures._make", make)
    p, now = Pictures(tmp_path / "pictures"), {"t": 1000}
    get = lambda opening="": p.get(lambda: dict(now), "mp4", opening)  # noqa: E731
    assert get("a")[0] == b"1000"
    now["t"] = 1060  # the vehicle is still there, or its line number went to another event
    assert get("a") == (b"1000", {"t": 1000}) and get("b")[0] == get()[0] == b"1060"
    (tmp_path / "1000.mp4").unlink()  # deleted meanwhile: said, not swapped for another
    with pytest.raises(Problem):
        get("a")
    for i in range(60):
        get(f"n{i}")
    assert len(p.on_screen) == 50 and "n59" in p.on_screen


def test_a_file_name_is_safe_whatever_the_camera_is_called():
    name = lambda *w: file_name("mp4", *w)["Content-Disposition"].split("filename=")[1]  # noqa: E731
    assert name('Gate "2"/../x\r\nSet-Cookie: a', "2026-12-24") == '"scenelog-Gate-2-x-Set-Cookie-a-2026-12-24.mp4"'
    assert name("मुख्य गेट", "2026-12-24") == '"scenelog-2026-12-24.mp4"'
    assert len(name("a" * 500, "2026-12-24")) < 100


def test_a_clip_whose_video_is_gone_is_said_to_be_missing(app, tmp_path):
    with_video(tmp_path)  # the diary knows a video, but the file was moved away
    d = app("GET", DAY)[1]
    clip = f"/media/{d['film']['clips'][0]['entry']}/start.mp4"
    assert app("HEAD", clip)[0].status == 404
    r, said = app("GET", clip)
    assert r.status == 404 and "no longer" in said["error"]
    assert not any(o["what"] == "Played a clip" for o in app("GET", "/api/privacy")[1]["opened"])


def test_page_and_cameras_open(app):
    r, page = app("GET", "/")
    assert r.status == 200 and b"SceneLog" in page and "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert app("GET", "/api/cameras")[1][0]["days"] == [{"date": "2026-12-24", "lines": 1}]


def test_a_click_and_a_correction_are_kept(app):
    a = app("GET", DAY)[1]["alerts"][0]
    assert app("POST", "/api/click", {"alert": a["id"], "useful": False}, **MINE)[0].status == 200
    e = app("GET", DAY)[1]["entries"][0]
    app("POST", "/api/fix", {"entry": e["id"], "changes": {"end_s": 37020.0}}, **MINE)
    d = app("GET", DAY)[1]
    assert d["alerts"][0]["useful"] is False
    assert (d["entries"][0]["end_s"], d["entries"][0]["original"], d["entries"][0]["leaving_seen"]) == (37020.0, {"end_s": 37000.0}, 1)


def more_alerts(tmp_path, times, rule="long"):
    """The day gets a second recording with a vehicle arriving at each of these times, and an alert at once."""
    s = Store(tmp_path / "scenelog.db")
    s.save_entries(s.recording(1, "2026-12-24", 39700.0, 43300.0, [{"name": "b", "start_s": 39700.0, "end_s": 43300.0}]), [
        {"place": "bay", "kind": "visit", "what": "vehicle", "start_s": t, "end_s": 43000.0, "arrival_seen": True, "leaving_seen": False,
         "alerts": [{"rule": rule, "name": "Stayed long", "s": t}]} for t in times])
    s.close()


def test_repeated_alerts_are_one_everywhere(app, tmp_path):
    more_alerts(tmp_path, [40000.0, 40100.0, 40300.0, 40301.0])
    d = app("GET", DAY)[1]
    assert [j["alerts"] for j in d["joined"]] == [[1], [2, 3, 4], [5]] and [j["id"] for j in d["joined"]] == [1, 2, 5]
    assert sorted(i for j in d["joined"] for i in j["alerts"]) == [a["id"] for a in d["alerts"]]  # nothing lost
    assert d["film"]["counts"]["alerts"] == app("GET", "/api/cameras")[1][0]["newest"]["alerts"] == 3  # the end card and Home
    head, *rows = app("GET", "/api/day.csv?camera=Yard&date=2026-12-24")[1].decode("utf-8-sig").splitlines()
    assert head.endswith(",alert number") and [r.split(",")[-1] for r in rows] == ["1", "2", "2", "2", "3"]


def test_a_line_in_two_alerts_has_both_numbers_and_a_hidden_one_has_none(app, tmp_path):
    more_alerts(tmp_path, [40000.0], "other")
    s = Store(tmp_path / "scenelog.db")
    with s.db:
        s.db.execute("INSERT INTO alerts (entry_id, rule, name, s) VALUES (2, 'long', 'Too long', 41000.0)")
    s.close()
    last = lambda: [r.split(",")[-1] for r in app("GET", "/api/day.csv?camera=Yard&date=2026-12-24")[1].decode("utf-8-sig").splitlines()[1:]]  # noqa: E731
    assert last() == ["1", "2; 3"]
    app("POST", "/api/mute", {"alert": 1, "hide": True}, **MINE)
    assert last() == ["", "1"] and app("GET", "/api/cameras")[1][0]["newest"]["alerts"] == 1


def test_already_there_means_not_seen_arriving_and_there_within_a_minute(tmp_path):
    s = Store(tmp_path / "scenelog.db")
    s.save_entries(s.recording(s.camera("Yard", {"places": []}), "2026-12-24", 36000.0, 39600.0, []), [
        {"place": "bay", "kind": "visit", "what": "vehicle", "start_s": 36000.0 + t, "end_s": 39000.0, "arrival_seen": came, "leaving_seen": False}
        for t, came in ((22, False), (30, True), (60, False), (61, False))])
    assert [e["from_start"] for e in day(s, "Yard", "2026-12-24")["entries"]] == [True, False, True, False]
    s.close()


def test_one_answer_is_saved_on_every_alert_or_on_none(app, tmp_path):
    more_alerts(tmp_path, [40000.0, 40100.0])
    useful = lambda: [a["useful"] for a in app("GET", DAY)[1]["alerts"]]  # noqa: E731
    assert app("POST", "/api/click", {"alerts": [2, 99], "useful": False}, **MINE)[0].status == 404 and useful() == [None] * 3
    assert app("POST", "/api/click", {"alerts": [], "useful": False}, **MINE)[0].status == 404
    assert app("POST", "/api/click", {"alerts": 2, "useful": False}, **MINE)[0].status == 400
    assert app("POST", "/api/click", {"alerts": [2, 3], "useful": False}, **MINE)[0].status == 200 and useful() == [None, False, False]


def test_a_removed_line_takes_its_alert_along_and_can_be_put_back(app):
    e = app("GET", DAY)[1]["entries"][0]
    app("POST", "/api/fix", {"entry": e["id"], "changes": {"removed": True, "end_s": 37100.0}}, **MINE)
    d = app("GET", DAY)[1]
    assert d["entries"][0]["removed"] and d["alerts"] == []
    app("POST", "/api/undo", {"entry": e["id"]}, **MINE)
    d = app("GET", DAY)[1]
    assert (d["entries"][0]["removed"], d["entries"][0]["end_s"], len(d["alerts"])) == (False, 37000.0, 1)


def test_a_missed_line_can_be_added_only_where_there_is_video(app):
    new = {"camera": "Yard", "date": "2026-12-24", "place": "bay", "start_s": 38000.0, "end_s": 38100.0}
    assert app("POST", "/api/add", new, **MINE)[0].status == 200
    e = app("GET", DAY)[1]["entries"][1]
    assert (e["by_person"], e["kind"], e["arrival_seen"], e["leaving_seen"]) == (True, "visit", 1, 1)
    assert app("POST", "/api/add", new | {"start_s": 100.0}, **MINE)[0].status == 400
    assert app("POST", "/api/add", new | {"place": "gate"}, **MINE)[0].status == 400


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to read the page's script")
def test_the_page_script_has_no_mistake_that_stops_it(tmp_path):
    page = PAGE.read_text()
    script = tmp_path / "page.js"
    script.write_text(page[page.rindex("<script>") + 8:page.rindex("</script>")])
    r = subprocess.run(["node", "--check", str(script)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_no_two_parts_of_the_page_share_a_name():
    ids = re.findall(r' id="([^"]+)"', PAGE.read_text())  # the script finds a part by its name, and gets the first one
    assert sorted(ids) == sorted(set(ids))


def test_a_search_in_words_gives_the_filters(app):
    r, d = app("POST", "/api/find", {"text": "white van after 10", "camera": "Yard", "date": "2026-12-24"}, **MINE)
    assert r.status == 200 and (d["kinds"], d["colours"], d["span"], d["from"]) == (["car", "truck"], ["white or silver"], "after", 36000)
    assert app("POST", "/api/find", {"text": "vehicles", "camera": "Yard", "date": "2026-12-24"}, **MINE)[1]["n"] == 1


def test_other_sites_cannot_read_or_change_the_diary(app):
    assert app("GET", DAY, Host="evil.example")[0].status == 403
    assert app("GET", "/media/1/start.jpg", **{"Sec-Fetch-Site": "cross-site"})[0].status == 403
    a = app("GET", DAY)[1]["alerts"][0]
    assert app("POST", "/api/click", {"alert": a["id"], "useful": True})[0].status == 403
    assert app("GET", DAY)[1]["alerts"][0]["useful"] is None


def test_wrong_requests_get_a_clear_answer(app):
    assert app("GET", "/media/1/start.jpg")[0].status == 404
    assert app("GET", "/media/../../etc/passwd")[0].status == 404
    assert app("POST", "/api/fix", {"entry": 99, "changes": {"end_s": 1}}, **MINE)[0].status == 404
    e = app("GET", DAY)[1]["entries"][0]["id"]
    for bad in ({"end_s": 5}, {"start_s": "soon"}, {"direction": "in"}, {"place": "x"}):
        assert app("POST", "/api/fix", {"entry": e, "changes": bad}, **MINE)[0].status == 400
    assert app("POST", "/api/click", {"alert": 99, "useful": True}, **MINE)[0].status == 404


def test_saving_a_drawing_puts_the_video_in_line(tmp_path, monkeypatch):
    import numpy as np

    import scenelog.app as appmod
    from scenelog.phone import VideoFacts

    facts = VideoFacts("a.mov", 1920, 1080, 3600.0, "hevc", 30.0, False, 0, False, None)
    monkeypatch.setattr(appmod, "facts_of", lambda p: facts)
    monkeypatch.setattr(appmod, "picture", lambda p, at: np.zeros((1080, 1920, 3), np.uint8))
    s = Store(tmp_path / "s.db")
    busy = {"id": "busy", "name": "Busy", "type": "busy", "count": 3, "minutes": 2, "place": "gate"}
    s.camera("Yard", {"places": [], "rules": [busy]})
    up = appmod.Setup(tmp_path / "in", tmp_path / "views", tmp_path / "stills", None)
    (tmp_path / "in/a.mov").write_bytes(b"x")
    body = {"video": "a.mov", "camera": "yard", "started": "2026-12-30T09:00:00", "places": [
        {"type": "line", "name": "gate", "line": [[600, 380], [600, 560]], "in_point": [300, 470]}]}
    with pytest.raises(appmod.SetupProblem, match="already a camera"):
        up.save(s, body)
    up.save(s, body | {"existing": True})
    (job,) = s.jobs()
    assert (job["camera"], job["started"], job["state"]) == ("Yard", "2026-12-30 09:00:00", "waiting")
    assert job["scene"]["rules"] == [busy] and np.load(job["scene"]["home_view"]).shape == (90, 160)


def test_the_spreadsheet_has_the_corrected_day(app):
    e = app("GET", DAY)[1]["entries"][0]
    app("POST", "/api/fix", {"entry": e["id"], "changes": {"end_s": 37060.0}}, **MINE)
    r, data = app("GET", "/api/day.csv?camera=Yard&date=2026-12-24")
    head, row = data.decode("utf-8-sig").splitlines()
    assert "scenelog-Yard-2026-12-24.csv" in r.headers["Content-Disposition"] and head.startswith("date,camera")
    assert row == "2026-12-24,Yard,bay,vehicle,,visit,,10:01:40,10:17:40,16.0,yes,yes,Stayed long,corrected,,10:16:40,1"


def test_nothing_opens_without_signing_in(app):
    out = {"Cookie": ""}
    for url in (DAY, "/api/cameras", "/api/jobs", "/api/privacy", "/api/videos", "/media/1/start.jpg", "/api/day.csv?camera=Yard&date=2026-12-24"):
        assert app("GET", url, **out)[0].status == 401, url
    for url in ("/api/fix", "/api/click", "/api/setup", "/api/keep", "/api/people", "/api/sign-out"):
        assert app("POST", url, {}, **MINE, **out)[0].status == 401, url
    assert app("GET", "/", **out)[0].status == 200
    assert app("GET", "/api/me", **out)[1] == {"login": True, "first": False, "name": None, "manager": False, "example": False}
    assert app("POST", "/api/first", {"name": "Eve", "password": OTHER}, **MINE, **out)[0].status == 400


@pytest.fixture
def open_app(tmp_path):
    """The app as it starts today: no login, only the key in the address it prints."""
    path = tmp_path / "scenelog.db"
    s = Store(path)
    for name in ("Yard", "Gate"):
        s.save_entries(s.recording(s.camera(name, {"places": []}), "2026-12-24", 0.0, 3600.0, [{"name": "a", "start_s": 0.0, "end_s": 3600.0}]),
                       [{"place": "bay", "kind": "visit", "start_s": 60.0, "end_s": 90.0, "arrival_seen": True, "leaving_seen": True}])
    s.close()
    server = make_server(path, 0, login=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def ask(method, url, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        c.request(method, url, json.dumps(body) if body is not None else None, headers)
        r = c.getresponse()
        data = r.read()
        return r, json.loads(data) if r.headers["Content-Type"] == "application/json" else data

    ask.server, ask.path = server, path
    yield ask
    server.shutdown()
    server.server_close()


def test_without_a_login_the_address_scenelog_prints_opens_everything(open_app):
    r, _ = open_app("GET", open_app.server.page.split(str(open_app.server.server_port))[1])
    cookie = r.headers["Set-Cookie"]
    assert (r.status, r.headers["Location"]) == (303, "/") and "HttpOnly" in cookie and "SameSite=Strict" in cookie
    me = {"Cookie": cookie.split(";")[0]}
    assert open_app("GET", "/api/me", **me)[1] == {"login": False, "first": False, "name": "You", "manager": True, "example": False}
    cams = {c["name"]: c for c in open_app("GET", "/api/cameras", **me)[1]}
    assert cams["Yard"]["newest"]["covered"] == [[0.0, 3600.0]] and [e["start_s"] for e in cams["Yard"]["newest"]["entries"]] == [60.0]
    e = open_app("GET", DAY, **me)[1]["entries"][0]
    open_app("POST", "/api/fix", {"entry": e["id"], "changes": {"end_s": 95.0}}, **MINE, **me)
    assert open_app("GET", DAY, **me)[1]["entries"][0]["by"] == "You"
    assert open_app("GET", "/api/privacy", **me)[1]["opened"] == []  # nobody signs in, so there is no list of who did what
    for url in ("/api/people", "/api/first", "/api/sign-in", "/api/password"):
        assert open_app("POST", url, {"name": "Eve", "password": OTHER}, **MINE, **me)[0].status == 404, url


def test_without_a_login_nothing_opens_without_the_key(open_app):
    name = open_app("GET", "/?key=" + open_app.server.page.split("key=")[1])[0].headers["Set-Cookie"].split("=")[0]
    for cookie in ("", f"{name}=", f"{name}=guess", f"{name}=\u00e9"):
        for url in (DAY, "/api/cameras", "/api/jobs", "/api/privacy", "/api/videos", "/media/1/start.jpg", "/setup/still.jpg?video=a.mov"):
            assert open_app("GET", url, Cookie=cookie)[0].status == 401, url
        for url in ("/api/fix", "/api/setup", "/api/keep", "/api/camera/remove", "/api/example", "/api/add-video"):
            assert open_app("POST", url, {}, **MINE, Cookie=cookie)[0].status == 401, url
    r, page = open_app("GET", "/?key=guess")
    assert r.status == 200 and "Set-Cookie" not in r.headers
    assert open_app("GET", "/api/me")[1]["name"] is None
    lock = open_app.path.with_suffix(".lock")
    assert lock.read_text() == open_app.server.page and lock.stat().st_mode & 0o077 == 0  # only this account can read the key


def test_a_camera_can_be_removed(open_app):
    me = {"Cookie": open_app("GET", "/?key=" + open_app.server.page.split("key=")[1])[0].headers["Set-Cookie"].split(";")[0]}
    assert open_app("POST", "/api/camera/remove", {"camera": "Yard"}, **MINE, **me)[0].status == 200
    assert [c["name"] for c in open_app("GET", "/api/cameras", **me)[1]] == ["Gate"]
    assert open_app("POST", "/api/camera/remove", {"camera": "Yard"}, **MINE, **me)[0].status == 400


def test_the_cookie_cannot_be_read_by_scripts_or_sent_by_other_sites(app):
    r, _ = app("POST", "/api/sign-in", {"name": "Asha", "password": PASSWORD}, **MINE)
    assert "HttpOnly" in r.headers["Set-Cookie"] and "SameSite=Strict" in r.headers["Set-Cookie"]
    assert app("POST", "/api/sign-in", {"name": "Asha", "password": OTHER}, **MINE)[0].status == 400
    mine = r.headers["Set-Cookie"].split(";")[0]
    assert app("GET", DAY, Cookie='odd={"a": [1; 2]}; ' + mine + "; theme=dark")[0].status == 200
    app("POST", "/api/sign-out", {}, **MINE)
    assert app("GET", DAY, Cookie=mine)[0].status == 401


def test_only_a_manager_changes_cameras_people_and_privacy(app):
    app("POST", "/api/people", {"name": "Ravi", "password": OTHER}, **MINE)
    app("POST", "/api/sign-in", {"name": "Ravi", "password": OTHER}, **MINE)
    assert app("GET", DAY)[0].status == 200
    for url in ("/api/privacy", "/api/videos", "/setup/still.jpg?video=a.mov"):
        assert app("GET", url)[0].status == 403, url
    for url in ("/api/people", "/api/people/remove", "/api/keep", "/api/notice", "/api/setup", "/api/job", "/api/open-folder", "/api/add-video", "/api/remove-video"):
        assert app("POST", url, {}, **MINE)[0].status == 403, url
    e = app("GET", DAY)[1]["entries"][0]
    app("POST", "/api/fix", {"entry": e["id"], "changes": {"end_s": 37060.0}}, **MINE)
    assert app("GET", DAY)[1]["entries"][0]["by"] == "Ravi"
    app("POST", "/api/sign-in", {"name": "Asha", "password": PASSWORD}, **MINE)
    did = [(o["who"], o["what"], o["about"]) for o in app("GET", "/api/privacy")[1]["opened"]]
    assert ("Ravi", "Corrected a line", "Yard, 2026-12-24, bay at 10:01:40") in did
    assert did.count(("Ravi", "Opened the diary", "Yard, 2026-12-24")) == 1


def test_a_new_password_needs_the_old_one(app):
    assert app("POST", "/api/password", {"old": OTHER, "new": OTHER}, **MINE)[0].status == 400
    assert app("POST", "/api/password", {"old": PASSWORD, "new": OTHER}, **MINE)[0].status == 200
    assert app("GET", DAY)[0].status == 200
    assert app("POST", "/api/sign-in", {"name": "Asha", "password": PASSWORD}, **MINE)[0].status == 400


def test_deleting_at_once_is_said_first(app, tmp_path):
    s = Store(tmp_path / "scenelog.db")
    with s.db:
        s.db.execute("UPDATE recordings SET added_at = '2026-01-01T00:00:00'")
    s.close()
    ask = {"video_days": 30, "line_days": 30}
    r = app("POST", "/api/keep", ask, **MINE)[1]
    assert r == {"ok": False, "would_delete": {"recordings": 0, "videos": 0, "gb": 0.0, "lines": 1, "days": ["2026-12-24"]}}
    assert len(app("GET", DAY)[1]["entries"]) == 1 and app("GET", "/api/privacy")[1]["keep"]["video_days"] is None
    assert app("POST", "/api/keep", ask | {"yes": [0, 7]}, **MINE)[1]["ok"] is False  # a yes to something else
    assert app("POST", "/api/keep", ask | {"yes": [0, 1]}, **MINE)[1]["ok"] is True
    assert app("GET", DAY)[1]["entries"] == [] and app("GET", "/api/privacy")[1]["keep"] == ask
    assert app("POST", "/api/keep", {"video_days": 30, "line_days": 7}, **MINE)[0].status == 400


def test_the_wall_notice_is_kept(app):
    n = {"who": "Rao Transport", "contact": "the office", "why": ["vehicles", "x"]}
    assert app("POST", "/api/notice", n | {"contact": " "}, **MINE)[0].status == 400
    assert app("POST", "/api/notice", n, **MINE)[0].status == 200
    assert app("GET", "/api/privacy")[1]["notice"] == {"who": "Rao Transport", "contact": "the office", "why": ["vehicles"]}


# -- a live camera: the address never comes back to the page --------------------------
ADDRESS, WORD = "rtsp://10.9.8.7:554/secret-path", "swordfish-7"
PLACES = [{"name": "bay", "type": "area", "polygon": [[10, 10], [600, 10], [600, 300]], "look_for": ["vehicle"], "minutes": 5}]


@pytest.fixture
def live_app(app, tmp_path, monkeypatch):
    """The app with a pretend camera behind it: ask, and the memory file."""
    monkeypatch.setattr("scenelog.app.one_picture", lambda url: np.zeros((360, 640, 3), np.uint8))
    monkeypatch.setattr("scenelog.app.Setup._blurred_still", lambda self, rgb, out: out.write_bytes(b"jpg"))
    return app, tmp_path / "scenelog.db"


def look(ask, **more):
    return ask("POST", "/api/live/look", {"address": ADDRESS, "name": "guest", "password": WORD} | more, **MINE)


def test_set_up_start_stop_and_forget_without_the_address_coming_back(live_app):
    ask, path = live_app
    said = []

    def do(*a, **k):
        r, d = ask(*a, **k)
        said.append(d if isinstance(d, bytes) else json.dumps(d).encode())
        return r, d

    p = look(do)[1]
    assert p["size"] == [640, 360]
    assert do("GET", f"/setup/still.jpg?live={p['live']}")[0].status == 200
    assert do("GET", "/setup/still.jpg?live=0000")[0].status == 400
    r, d = do("POST", "/api/setup", {"live": p["live"], "camera": "Gate", "places": PLACES}, **MINE)
    assert r.status == 200, d
    s = Store(path)
    (c,) = s.live()
    assert c["watching"] and c["address"] == "rtsp://guest:swordfish-7@10.9.8.7:554/secret-path" and c["scene"]["size"] == [640, 360]
    s.close()
    assert do("GET", "/api/live")[1] == [{"camera": "Gate", "watching": True}]
    assert do("POST", "/api/live/do", {"camera": "Gate", "do": "forget"}, **MINE)[0].status == 409  # stop first
    assert do("POST", "/api/live/do", {"camera": "Gate", "do": "stop"}, **MINE)[0].status == 200
    assert do("POST", "/api/live/look", {"camera": "Gate"}, **MINE)[0].status == 200  # draw again, no address needed
    assert do("POST", "/api/live/do", {"camera": "Gate", "do": "forget"}, **MINE)[0].status == 200
    assert do("POST", "/api/live/do", {"camera": "Gate", "do": "start"}, **MINE)[0].status == 404
    for url in ("/api/cameras", "/api/privacy", "/api/jobs", "/api/live"):
        do("GET", url)
    assert do("POST", "/api/live/look", {"address": ADDRESS + " x", "password": WORD}, **MINE)[0].status == 400
    everything = b" ".join(said)
    assert b"10.9.8.7" not in everything and b"secret-path" not in everything and WORD.encode() not in everything


def test_only_a_manager_reaches_a_live_camera(live_app):
    ask, _ = live_app
    ask("POST", "/api/people", {"name": "Guard", "password": OTHER, "manager": False}, **MINE)
    ask("POST", "/api/sign-out", {}, **MINE)
    ask("POST", "/api/sign-in", {"name": "Guard", "password": OTHER}, **MINE)
    assert look(ask)[0].status == 403
    assert ask("POST", "/api/live/do", {"camera": "Gate", "do": "start"}, **MINE)[0].status == 403
    assert ask("GET", "/api/live")[0].status == 200


def test_one_camera_at_a_time(live_app):
    ask, path = live_app
    for name in ("Gate", "Yard 2"):
        p = look(ask)[1]
        assert ask("POST", "/api/setup", {"live": p["live"], "camera": name, "places": PLACES}, **MINE)[0].status == 200
    s = Store(path)
    assert {c["camera"]: bool(c["watching"]) for c in s.live()} == {"Gate": False, "Yard 2": True}
    s.close()
    r, d = ask("POST", "/api/live/do", {"camera": "Gate", "do": "start"}, **MINE)
    assert r.status == 409 and "one live camera at a time" in d["error"]


def test_alerts_like_one_can_be_hidden_and_shown_again_by_a_manager(app):
    a = app("GET", DAY)[1]["alerts"][0]
    assert (a["hidden"], a["alike"]) == (False, "Stayed long")
    assert app("POST", "/api/mute", {"alert": a["id"], "hide": True}, **MINE)[0].status == 200
    d = app("GET", DAY)[1]
    assert d["alerts"][0]["hidden"] and d["entries"][0]["alerts"] == []  # kept, but no longer shown
    app("POST", "/api/mute", {"alert": a["id"], "hide": False}, **MINE)
    d = app("GET", DAY)[1]
    assert not d["alerts"][0]["hidden"] and d["entries"][0]["alerts"] == ["Stayed long"]
    app("POST", "/api/people", {"name": "Ravi", "password": OTHER}, **MINE)
    app("POST", "/api/sign-in", {"name": "Ravi", "password": OTHER}, **MINE)
    assert app("POST", "/api/mute", {"alert": a["id"], "hide": True}, **MINE)[0].status == 403


def test_a_chosen_video_is_copied_once_under_its_own_name(tmp_path, monkeypatch):
    from scenelog import app as appmod
    monkeypatch.setattr(appmod, "picture", lambda p, at: None)
    up = appmod.Setup(tmp_path / "in", tmp_path / "views", tmp_path / "stills", None)

    def take(name, data, changed=1_700_000_000_000, size=None):
        return up.take(name, changed, size or len(data), io.BytesIO(data).read)

    assert take("IMG_1.MOV", b"one") == "IMG_1.MOV" and take("IMG_1.MOV", b"one") == "IMG_1.MOV"
    assert take("IMG_1.MOV", b"another") == "IMG_1 2.MOV"  # a different video of the same name is kept beside it
    assert take("../../out.mov", b"x") == "-..-out.mov"  # it cannot leave the folder
    assert int((tmp_path / "in/IMG_1.MOV").stat().st_mtime) == 1_700_000_000
    for name, data, size in (("notes.txt", b"x", None), ("half.mov", b"half", 99)):
        with pytest.raises(appmod.Problem):
            take(name, data, size=size)
    monkeypatch.setattr(appmod, "picture", lambda p, at: 1 / 0)
    with pytest.raises(appmod.Problem, match="cannot read"):
        take("bad.mov", b"bad")
    monkeypatch.setattr(appmod.shutil, "disk_usage", lambda p: type("D", (), {"free": 10})())
    with pytest.raises(appmod.Problem, match="free space"):
        take("big.mov", b"big")
    assert sorted(p.name for p in (tmp_path / "in").iterdir()) == ["-..-out.mov", "IMG_1 2.MOV", "IMG_1.MOV"]


def test_half_a_video_from_last_time_is_cleared_away(tmp_path):
    from scenelog import app as appmod
    (tmp_path / "in").mkdir()
    (tmp_path / "in/.adding-1234").write_bytes(b"half")
    appmod.Setup(tmp_path / "in", tmp_path / "views", tmp_path / "stills", None)
    assert not list((tmp_path / "in").iterdir())


def test_a_second_app_on_the_same_diary_is_refused(tmp_path):
    path = tmp_path / "scenelog.db"
    first = make_server(path, 0)
    with pytest.raises(OSError):
        make_server(path, 0)
    first.server_close()
    make_server(path, 0).server_close()
