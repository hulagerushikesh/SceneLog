import datetime as dt
import sqlite3

import numpy as np
import pytest

import scenelog.setup as setup
from scenelog.alerts import alerts
from scenelog.areas import Area
from scenelog.gate import Gate
from scenelog.phone import VideoFacts
from scenelog.store import SCHEMA, Store

SIZE = (1920, 1080)
BAY = {"type": "area", "name": " Bay 1 ", "polygon": [[0, 500], [900, 500], [900, 1000], [0, 1000]], "alert": {"minutes": 30}}
GATE = {"type": "line", "name": "Gate", "line": [[600, 380], [600, 560]], "in_point": [300, 470], "look_for": ["person", "vehicle"],
        "alert": {"from": "20:00", "to": "06:00"}}


def scene(*places, camera="Yard"):
    return setup.scene_from({"camera": camera, "places": list(places)}, SIZE)


def test_a_drawing_becomes_the_same_settings_the_runs_use():
    s = scene(BAY, GATE)
    assert [p["name"] for p in s["places"]] == ["Bay 1", "Gate"] and s["places"][1]["look_for"] == ["person", "vehicle"]
    assert [(r["type"], r["place"]) for r in s["rules"]] == [("stay_longer", "Bay 1"), ("closed", "Gate")]
    assert Gate.from_json("Yard", s["places"][1]).in_point == (300.0, 470.0)


def test_an_area_drawn_to_the_edge_holds_vehicles_cut_by_the_edge():
    a = scene(BAY | {"polygon": [[5, 500], [900, 500], [900, 1078], [0, 1080]]})["places"][0]
    inside = Area("bay", tuple(tuple(p) for p in a["polygon"])).contains(np.array([[400.0, 1081.0], [-3.0, 700.0], [950.0, 700.0]]))
    assert inside.tolist() == [True, True, False] and a["polygon"][1] == [900.0, 500.0]


@pytest.mark.parametrize("change, says", [
    ({"polygon": [[0, 0], [9, 9]]}, "at least 3 corners"),
    ({"polygon": [], "name": ""}, "Draw the area on the picture"),
    ({"polygon": [[0, 500], [900, 1000], [900, 500], [0, 1000]]}, "cross each other"),
    ({"polygon": [[0, 0], [20, 0], [20, 20]]}, "too small"),
    ({"polygon": [[0, 0], [5000, 0], [20, 900]]}, "outside the picture"),
    ({"name": " "}, "a name"),
    ({"alert": {"minutes": -5}}, "alert time"),
])
def test_a_drawing_that_cannot_work_is_explained(change, says):
    with pytest.raises(setup.SetupProblem, match=says):
        scene(BAY | change)


def test_a_line_needs_two_ends_and_an_in_side():
    with pytest.raises(setup.SetupProblem, match="two ends"):
        scene(GATE | {"line": [[600, 380]]})
    with pytest.raises(setup.SetupProblem, match="which side"):
        scene(GATE | {"in_point": [600, 900]})


def test_camera_and_places_need_their_own_names():
    with pytest.raises(setup.SetupProblem, match="camera a name"):
        scene(BAY, camera="")
    with pytest.raises(setup.SetupProblem, match="at least one place"):
        scene()
    with pytest.raises(setup.SetupProblem, match="same name"):
        scene(BAY, BAY | {"name": "bay 1"})


def test_only_videos_in_the_folder_can_be_chosen(tmp_path, monkeypatch):
    monkeypatch.setattr(setup, "video_facts", lambda p: VideoFacts(p, 1920, 1080, 3600.0, "hevc", 30.0, False, 0, False, None, ["the video is only 1 minutes"]))
    (tmp_path / "in").mkdir()
    for name in ("in/a.MOV", "in/notes.txt", "in/.b.mov", "outside.mov"):
        (tmp_path / name).write_bytes(b"x")
    (only,) = setup.videos(tmp_path / "in")
    assert (only["name"], only["minutes"], only["notes"], only["started"]) == ("a.MOV", 60.0, [], None)
    for bad in ("../outside.mov", "notes.txt", ".b.mov", "gone.mov"):
        with pytest.raises(setup.SetupProblem):
            setup.pick(tmp_path / "in", bad)


def test_start_time_is_typed_or_from_the_file():
    f = VideoFacts("a", 1, 1, 1.0, "h264", 30.0, False, 0, False, dt.datetime(2026, 12, 30, 9, 0))
    assert setup.start_of({"started": "2026-12-30T10:15:00"}, f) == dt.datetime(2026, 12, 30, 10, 15)
    assert setup.start_of({}, f) == f.started
    f.started = None
    with pytest.raises(setup.SetupProblem, match="day and time"):
        setup.start_of({"started": "soon"}, f)


def test_alert_hours_may_run_past_midnight():
    rule = [{"id": "h", "name": "Night", "type": "closed", "from": "20:00", "to": "06:00"}]
    seen = [{"s": h * 3600.0, "dir": "in"} for h in (5, 12, 21)]
    assert [a["index"] for a in alerts(seen, rule)] == [0, 2]


def test_an_older_memory_file_is_brought_up_to_date(tmp_path):
    db = sqlite3.connect(tmp_path / "old.db")
    db.executescript(SCHEMA + "PRAGMA user_version = 1;")
    db.close()
    s = Store(tmp_path / "old.db")
    cam = s.camera("Yard", {"places": []})
    s.add_job(cam, {"places": []}, "/v/a.mov", "2026-12-30 09:00:00")
    (j,) = s.jobs()
    assert (j["camera"], j["state"], j["done"]) == ("Yard", "waiting", 0)
