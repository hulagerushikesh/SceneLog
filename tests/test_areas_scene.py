import json

import numpy as np

from scenelog.areas import Area, AreaConfig, area_stays, occupancy
from scenelog.events import Track
from scenelog.scene import load_scene, scene_events

SQUARE = Area("bay", ((100, 100), (300, 100), (300, 300), (100, 300)))


def track(tid, xs, ys, t0=0.0, dt=0.2, kind="vehicle"):
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    times = t0 + dt * np.arange(len(xs))
    boxes = np.stack([xs - 20, ys - 30, xs + 20, ys], axis=1)  # foot point = (x, y)
    return Track(tid, kind, times, boxes)


def test_contains():
    assert SQUARE.contains(np.array([[200, 200], [50, 200], [300.5, 200]])).tolist() == [True, False, False]


def test_enter_stay_leave():
    xs = [50] * 10 + [200] * 300 + [400] * 10  # 2 s outside, 60 s inside, 2 s outside
    s = area_stays([track(1, xs, [200] * len(xs))], SQUARE)
    assert len(s) == 1 and s[0].entered and s[0].left
    assert abs(s[0].duration - 59.8) < 0.3


def test_flicker_and_people_ignored():
    xs = [200] * 50 + [310] * 2 + [200] * 50  # leaves for 0.4 s: not a real exit
    assert len(area_stays([track(1, xs, [200] * len(xs))], SQUARE)) == 1
    assert area_stays([track(2, [200] * 50, [200] * 50, kind="person")], SQUARE) == []


def test_broken_track_joined_and_occupancy():
    a = track(1, [50] * 10 + [200] * 50, [200] * 60)  # ends inside at 11.8 s
    b = track(2, [205] * 50 + [400] * 10, [200] * 60, t0=14.0)  # starts inside 2.2 s later
    s = area_stays([a, b], SQUARE, AreaConfig())
    assert len(s) == 1 and s[0].track_ids == (1, 2) and s[0].entered and s[0].left
    assert occupancy(s, np.array([1.0, 5.0, 30.0])).tolist() == [0, 1, 0]


def test_join_clips_joins_a_stay_cut_by_the_clip_boundary():
    from scenelog.scene import join_clips

    box = [100, 100, 200, 200]
    a = {"event": "stay", "place": "bay", "kind": "vehicle", "time_s": 250, "start": 250, "end": 299.8,
         "duration": 49.8, "entered": True, "left": False, "track_ids": [1], "box": box, "end_box": box}
    b = {"event": "stay", "place": "bay", "kind": "vehicle", "time_s": 0.2, "start": 0.2, "end": 30,
         "duration": 29.8, "entered": False, "left": True, "track_ids": [7], "box": box, "end_box": box}
    out = join_clips([(1000, 1300, [a]), (1300, 1600, [b])])
    assert len(out) == 1 and out[0]["start_s"] == 1250 and out[0]["end_s"] == 1330
    assert out[0]["duration"] == 80 and out[0]["left"] and out[0]["track_ids"] == [1, 7]


def test_scene_file_and_events(tmp_path):
    scene = {"camera": "X", "places": [
        {"name": "gate", "type": "line", "line": [[150, 0], [150, 400]], "in_point": [300, 200], "look_for": ["person"],
         "in_word": "toward", "out_word": "away"},
        {"name": "bay", "type": "area", "polygon": [[100, 100], [300, 100], [300, 300], [100, 300]]}],
        "rules": [{"id": "r", "type": "stay_longer", "minutes": 1, "place": "bay"}]}
    p = tmp_path / "s.json"
    p.write_text(json.dumps(scene))
    sc = load_scene(p)
    walker = track(1, np.linspace(50, 250, 40), [200] * 40, kind="person")
    car = track(2, [50] * 10 + [200] * 50 + [400] * 10, [200] * 70)
    ev = scene_events(sc, [walker, car])
    cross = [e for e in ev if e["event"] == "cross"]
    stay = [e for e in ev if e["event"] == "stay"]
    assert len(cross) == 1 and cross[0]["kind"] == "person" and cross[0]["dir_word"] == "toward"
    assert len(stay) == 1 and stay[0]["kind"] == "vehicle"
    bad = dict(scene, rules=[{"id": "r", "type": "busy", "place": "nowhere"}])
    p.write_text(json.dumps(bad))
    try:
        load_scene(p)
        raise AssertionError("expected an error")
    except ValueError:
        pass
