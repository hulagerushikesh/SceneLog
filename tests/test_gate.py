import numpy as np

from scenelog.events import Track
from scenelog.gate import Gate, GateConfig, gate_log

GATE = Gate("TEST", (500.0, 300.0), (500.0, 700.0), (800.0, 500.0))  # vertical line, "in" on the right


def car(tid, xs, t0=0.0, y=500.0, fps=5.0):
    xs = np.asarray(xs, float)
    times = t0 + np.arange(len(xs)) / fps
    boxes = np.stack([xs - 60, np.full_like(xs, y - 80), xs + 60, np.full_like(xs, y)], axis=1)
    return Track(tid, "vehicle", times, boxes)


def test_car_driving_right_is_logged_once_as_in():
    log = gate_log([car(1, np.linspace(100, 900, 20))], GATE)
    assert [(c.direction, c.track_ids) for c in log] == [("in", (1,))]
    assert 1.5 < log[0].time_s < 2.4


def test_car_driving_left_is_out_and_people_are_ignored():
    person = Track(2, "person", np.arange(20) / 5, np.tile([[100, 400, 120, 500]], (20, 1)).astype(float))
    person.boxes[:, [0, 2]] += np.linspace(0, 800, 20)[:, None]
    log = gate_log([car(1, np.linspace(900, 100, 20)), person], GATE)
    assert [c.direction for c in log] == ["out"]


def test_parked_car_jittering_on_the_line_is_not_logged():
    xs = 500 + 10 * np.sin(np.arange(100))
    assert gate_log([car(1, xs)], GATE) == []


def test_crossing_far_from_the_segment_is_not_logged():
    assert gate_log([car(1, np.linspace(100, 900, 20), y=1200)], GATE) == []


def test_broken_track_across_the_line_is_joined():
    a = car(1, np.linspace(200, 470, 8))
    b = car(2, np.linspace(540, 800, 8), t0=a.end + 0.6)
    log = gate_log([a, b], GATE, GateConfig())
    assert [(c.direction, c.track_ids) for c in log] == [("in", (1, 2))]


def test_nothing_is_logged_while_the_camera_is_off_its_home_view():
    log = gate_log([car(1, np.linspace(100, 900, 20))], GATE, paused=[(1.0, 3.0)])
    assert log == []


def test_off_view_spans_join_and_widen():
    from scenelog.view import off_view_spans

    t = np.arange(10) / 2
    s = np.array([0.9, 0.9, 0.1, 0.1, 0.9, 0.9, 0.9, 0.9, 0.2, 0.9])
    assert off_view_spans(t, s, 0.3, margin_s=0.5) == [(0.5, 2.0), (3.5, 4.5)]
