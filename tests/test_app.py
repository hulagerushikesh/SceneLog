import http.client
import io
import json
import shutil
import subprocess
import threading

import numpy as np
import pytest

from scenelog import access
from scenelog.app import PAGE, make_server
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
        return r, json.loads(data) if r.headers["Content-Type"] == "application/json" else data

    ask("POST", "/api/first", {"name": "Asha", "password": PASSWORD}, **MINE)
    yield ask
    server.shutdown()
    server.server_close()


def test_a_day_has_its_lines_alerts_and_watched_time(app):
    _, d = app("GET", DAY)
    (e,) = d["entries"]
    assert (e["start_s"], e["arrival_seen"], e["leaving_seen"], e["alerts"], e["picture"]) == (36100.0, 1, 0, ["Stayed long"], False)
    assert d["covered"] == [[36000.0, 39600.0]] and d["paused"] == [[36000.0, 36005.0]] and d["unseen"] == [[36060.0, 36090.0]]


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


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to read the page's script")
def test_the_page_script_has_no_mistake_that_stops_it(tmp_path):
    page = PAGE.read_text()
    script = tmp_path / "page.js"
    script.write_text(page[page.rindex("<script>") + 8:page.rindex("</script>")])
    r = subprocess.run(["node", "--check", str(script)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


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
    assert row == "2026-12-24,Yard,bay,vehicle,,visit,,10:01:40,10:17:40,16.0,yes,yes,Stayed long,corrected,,10:16:40"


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
    for url in ("/api/people", "/api/people/remove", "/api/keep", "/api/notice", "/api/setup", "/api/job", "/api/open-folder", "/api/add-video"):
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
