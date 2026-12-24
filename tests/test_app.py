import http.client
import json
import threading

import pytest

from scenelog import access
from scenelog.app import make_server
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
                      "2026-12-24", 36000.0, 39600.0, [{"name": "a", "start_s": 36000.0, "end_s": 39600.0, "paused": [[-1.0, 5.0]]}])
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
        return r, json.loads(data) if r.headers["Content-Type"] == "application/json" else data

    ask("POST", "/api/first", {"name": "Asha", "password": PASSWORD}, **MINE)
    yield ask
    server.shutdown()
    server.server_close()


def test_a_day_has_its_lines_alerts_and_watched_time(app):
    _, d = app("GET", DAY)
    (e,) = d["entries"]
    assert (e["start_s"], e["arrival_seen"], e["leaving_seen"], e["alerts"], e["picture"]) == (36100.0, 1, 0, ["Stayed long"], False)
    assert d["covered"] == [[36000.0, 39600.0]] and d["paused"] == [[36000.0, 36005.0]]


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
    assert row == "2026-12-24,Yard,bay,vehicle,visit,,10:01:40,10:17:40,16.0,yes,yes,Stayed long,corrected,,10:16:40"


def test_nothing_opens_without_signing_in(app):
    out = {"Cookie": ""}
    for url in (DAY, "/api/cameras", "/api/jobs", "/api/privacy", "/api/videos", "/media/1/start.jpg", "/api/day.csv?camera=Yard&date=2026-12-24"):
        assert app("GET", url, **out)[0].status == 401, url
    for url in ("/api/fix", "/api/click", "/api/setup", "/api/keep", "/api/people", "/api/sign-out"):
        assert app("POST", url, {}, **MINE, **out)[0].status == 401, url
    assert app("GET", "/", **out)[0].status == 200
    assert app("GET", "/api/me", **out)[1] == {"first": False, "name": None, "manager": False}
    assert app("POST", "/api/first", {"name": "Eve", "password": OTHER}, **MINE, **out)[0].status == 400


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
    for url in ("/api/people", "/api/people/remove", "/api/keep", "/api/notice", "/api/setup", "/api/job", "/api/open-folder"):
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
