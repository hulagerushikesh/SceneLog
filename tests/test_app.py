import http.client
import json
import threading

import pytest

from scenelog.app import make_server
from scenelog.store import Store


@pytest.fixture
def app(tmp_path):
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

    def ask(method, url, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        c.request(method, url, json.dumps(body) if body is not None else None, headers)
        r = c.getresponse()
        data = r.read()
        return r, json.loads(data) if r.headers["Content-Type"] == "application/json" else data

    yield ask
    server.shutdown()
    server.server_close()


DAY = "/api/day?camera=Yard&date=2026-12-24"
MINE = {"X-SceneLog": "1"}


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
