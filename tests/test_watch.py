import numpy as np

from scenelog.scene import join_clips, stand_visits
from scenelog.watch import Day, not_seen_at_gaps

SCENE = {"camera": "Yard", "size": [1920, 1080], "rules": [], "places": [
    {"name": "gate", "type": "line", "line": [[960, 200], [960, 900]], "in_point": [1300, 550], "look_for": ["vehicle"]},
    {"name": "bay", "type": "area", "polygon": [[1200, 300], [1900, 300], [1900, 1000], [1200, 1000]], "look_for": ["vehicle"]}]}
T0 = 36000.0


def car(x):
    return [2, 0.9, x - 100, 500, x + 100, 640]


def drive(day, a, b, x_of, view=0.9):
    """Pictures from ``a`` to ``b`` with a car at ``x_of(s)`` (None: no car)."""
    for s in np.arange(a, b, 0.2):
        x = x_of(s)
        day.feed(round(float(s), 2), [] if x is None else [car(x)], view)


def passing(at, speed=200.0):
    """A car that is on the line (x = 960) at the moment ``at``."""
    return lambda s: x if 100 < (x := 960 + speed * (s - at)) < 1820 else None


def crossings(stretches):
    return [round(c0 + e["time_s"], 1) for c0, _, ev in stretches for e in ev if e["event"] == "cross"]


def test_a_car_crossing_right_at_a_seam_is_counted_once(tmp_path):
    for i, off in enumerate((-4.0, -1.0, -0.2, 0.0, 0.2, 1.0, 4.0)):
        day = Day(tmp_path / str(i), SCENE, 0.3)
        at = T0 + 300 + off
        drive(day, T0, T0 + 330, passing(at))
        stretches, _ = day.save()
        assert len(stretches) == 2 and len(crossings(stretches)) == 1, off
        assert abs(crossings(stretches)[0] - at) < 0.5


def test_a_parked_car_is_one_stay_across_seams_and_two_across_a_cut(tmp_path):
    day = Day(tmp_path, SCENE, 0.3)
    drive(day, T0, T0 + 700, lambda s: 1500)
    stays = [e for e in join_clips([tuple(x) for x in day.save()[0]]) if e["event"] == "stay"]
    assert len(stays) == 1 and stays[0]["end_s"] - stays[0]["start_s"] > 690
    day.cut()
    drive(day, T0 + 760, T0 + 800, lambda s: 1500)  # a minute without the camera
    stretches, sources = day.save()
    assert [round(c1) for _, c1, _ in stretches][-2:] == [T0 + 700, T0 + 800]
    assert len([e for e in join_clips([tuple(x) for x in stretches]) if e["event"] == "stay"]) == 2
    assert sources[-1]["start_s"] == T0 + 760 and sources[-2]["end_s"] < T0 + 701  # the gap is nobody's


def test_what_is_finished_survives_a_restart(tmp_path):
    day = Day(tmp_path, SCENE, 0.3)
    drive(day, T0, T0 + 20, passing(T0 + 10))
    day.save()  # and then the power goes
    day = Day(tmp_path, SCENE, 0.3)
    drive(day, T0 + 60, T0 + 80, passing(T0 + 70))
    stretches, sources = day.save()
    assert len(crossings(stretches)) == 2 and len(sources) == 2


def test_a_finished_video_gets_its_boxes_beside_it_with_its_own_times(tmp_path):
    day = Day(tmp_path, SCENE, 0.3)
    drive(day, T0, T0 + 70, lambda s: 1500)
    (tmp_path / "v-0000.mkv").write_bytes(b"x")
    day.video(tmp_path / "v-0000.mkv", T0 + 4, T0 + 64)
    first = day.save()[1][0]
    rows = np.load(first["dets"])["rows"]
    assert -0.6 < rows[0, 0] < 0 and 60 < rows[-1, 0] < 60.6 and first["video"].endswith("v-0000.mkv")


def test_pictures_missing_inside_a_video_file_are_said_and_the_file_is_listed_once(tmp_path):
    day = Day(tmp_path, SCENE, 0.3)
    drive(day, T0, T0 + 20, lambda s: 1500)
    drive(day, T0 + 40, T0 + 70, lambda s: 1500)  # the laptop slept, the connection went on
    (tmp_path / "v-0000.mkv").write_bytes(b"x")
    day.video(tmp_path / "v-0000.mkv", T0, T0 + 60)
    stretches, sources = day.save()
    assert [round(b - a) for a, b, _ in stretches] == [20, 30]
    assert [s["name"][:4] for s in sources] == ["v-00", "open"]
    assert sources[0]["unseen"] == [[19.8, 40.0]] and "unseen" not in sources[1]
    t = np.load(sources[0]["dets"])["rows"][:, 0]
    assert t.min() < 1 and ((t > 1) & (t < 19)).any()  # heads before the gap can still be blurred


def test_a_camera_back_within_two_seconds_starts_a_new_stretch(tmp_path):
    day = Day(tmp_path, SCENE, 0.3)
    drive(day, T0, T0 + 20, passing(T0 + 10))
    day.cut()
    drive(day, T0 + 21, T0 + 40, passing(T0 + 30))
    assert len(crossings(day.save()[0])) == 2


def test_a_turned_camera_pauses_the_diary(tmp_path):
    day = Day(tmp_path, SCENE, 0.3)
    drive(day, T0, T0 + 20, passing(T0 + 10), view=0.05)
    stretches, sources = day.save()
    assert crossings(stretches) == [] and sources[0]["paused"]


def test_nobody_is_said_to_leave_or_arrive_at_a_cut():
    v = [{"start_s": 100.0, "end_s": 299.0, "arrived": True, "departed": True},
         {"start_s": 350.0, "end_s": 500.0, "arrived": True, "departed": True}]
    not_seen_at_gaps(v, [(300.0, 345.0)])
    assert [(x["arrived"], x["departed"]) for x in v] == [(True, False), (False, True)]
    not_seen_at_gaps(v, [(500.0, 500.2)])  # a seam is not a gap
    assert v[1]["departed"]


def bay_visits(day):
    return [(round(v["start_s"] - T0), round(v["end_s"] - T0), v["arrived"], v["departed"])
            for v in stand_visits(SCENE, join_clips([tuple(x) for x in day.save()[0]]))]


def test_a_car_that_parks_or_leaves_right_at_a_seam_keeps_its_time(tmp_path):
    for i, off in enumerate((-6, -2, -0.4, 0, 0.4, 2, 6)):
        day = Day(tmp_path / f"in{i}", SCENE, 0.3)
        stop = T0 + 300 + off
        drive(day, T0, T0 + 400, lambda s, stop=stop: None if s < stop - 8 else min(1500, 1500 + 100 * (s - stop)))
        (v,) = bay_visits(day)
        assert abs(v[0] - (300 + off)) <= 2 and v[2:] == (True, False), (off, v)
        day = Day(tmp_path / f"out{i}", SCENE, 0.3)
        drive(day, T0, T0 + 400, lambda s, go=stop: x if (x := max(1500, 1500 + 100 * (s - go))) < 1850 else None)
        (v,) = bay_visits(day)
        assert abs(v[1] - (300 + off)) <= 2 and v[2:] == (False, True), (off, v)


def test_a_parked_car_is_one_visit_across_seams(tmp_path):
    day = Day(tmp_path, SCENE, 0.3)
    drive(day, T0, T0 + 700, lambda s: 1500)
    assert bay_visits(day) == [(0, 700, False, False)]
