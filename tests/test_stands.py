"""Stopping and leaving in a drawn area, on made-up drives."""
import json
import sys
from pathlib import Path

import numpy as np

from scenelog.areas import Area
from scenelog.events import Track
from scenelog.matching import LabelledEvent
from scenelog.scene import join_clips, stand_events, stand_visits
from scenelog.stands import Spots, join, pieces, stands, stops_and_leaves
from scenelog.tracking import Detections

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import arrival_test  # noqa: E402

EVERYWHERE = [Area("yard", ((0, 0), (2000, 0), (2000, 1100), (0, 1100)), ("vehicle",))]


def drive(points, tid=1, kind="vehicle", fps=5.0):
    """A 100 x 100 box whose middle goes through (time, x) points at y = 500."""
    ts, xs = zip(*points, strict=True)
    t = np.arange(ts[0], ts[-1] + 1e-6, 1 / fps)
    x = np.interp(t, ts, xs)
    return Track(tid, kind, t, np.stack([x - 50, np.full_like(x, 450), x + 50, np.full_like(x, 550)], axis=1))


def said(tracks, areas=EVERYWHERE):
    return [(e["event"], round(e["time_s"])) for e in stops_and_leaves(tracks, areas, 300.0)]


def test_comes_stands_and_leaves():
    assert said([drive([(10, 100), (20, 1100), (60, 1100), (70, 100)])]) == [("stopped", 20), ("left", 60)]


def test_passing_and_pausing_are_not_arrivals():
    assert said([drive([(10, 100), (30, 1900)])]) == []
    assert said([drive([(10, 100), (20, 1100), (22, 1100), (32, 100)])]) == []


def test_rolling_slowly_is_not_standing():
    assert said([drive([(10, 100), (20, 1100), (32, 1220), (42, 1900)])]) == []  # a tenth of its size a second


def test_the_times_are_when_it_is_at_rest():
    roll = [(10, 100), (20, 1100), (26, 1160), (60, 1160), (66, 1220), (76, 1900)]
    assert said([drive(roll)]) == [("stopped", 26), ("left", 60)]


def test_parked_all_along_has_no_times():
    assert said([drive([(0, 500), (299.8, 500)])]) == []


def test_only_inside_the_area():
    left_half = [Area("left", ((0, 0), (600, 0), (600, 1100), (0, 1100)), ("vehicle",))]
    assert said([drive([(10, 100), (20, 1100), (60, 1100), (70, 100)])], left_half) == []


def test_a_break_while_standing_is_one_stand():
    a = drive([(10, 100), (20, 1100), (40, 1100)])
    b = drive([(50, 1102), (80, 1102), (90, 100)], tid=2)
    assert len(stands([a, b], 300.0)) == 1
    assert said([a, b]) == [("stopped", 20), ("left", 80)]


def test_a_break_while_driving_up_still_counts():
    up = drive([(10, 100), (19, 1060)])
    parked = drive([(19.8, 1100), (60, 1100)], tid=2)
    assert said([up, parked]) == [("stopped", 20)]
    assert said([parked]) == []  # nobody saw it come


def test_followed_twice_is_logged_once():
    d = [(10, 100), (20, 1100), (60, 1100), (70, 100)]
    assert len(said([drive(d), drive(d, tid=2)])) == 2


def test_people_are_not_vehicles():
    assert said([drive([(10, 100), (20, 1100), (60, 1100)], kind="person")]) == []


def label(kind, a, b, x):
    return LabelledEvent(kind, a, b, {t: (x - 50, 450, x + 50, 550) for t in np.arange(a - 2, b + 2, 0.5).tolist()})


def test_labelled_pauses_are_told_apart():
    ms = arrival_test.moments([label("vehicle_stops", 8, 10, 500), label("vehicle_starts", 12, 14, 500),
                               label("vehicle_stops", 8, 10, 1500), label("vehicle_starts", 40, 42, 1500)])
    assert [m.pause for m in ms] == [True, True, False, False]


def test_each_label_is_used_once_and_kinds_must_agree():
    ms = arrival_test.moments([label("vehicle_stops", 8, 10, 500)])
    line = {"event": "stopped", "time_s": 11.0, "box": [450, 450, 550, 550]}
    assert arrival_test.match([line, dict(line)], ms) == {0: 0}
    assert arrival_test.match([line | {"event": "left"}], ms) == {}
    assert arrival_test.match([line | {"time_s": 13.0}], ms) == {}


def test_a_parked_car_whose_followed_number_is_taken_by_a_passer_stays_parked():
    # number 1 is parked at 1100, then runs off with the car driving past; number 2 is left on the parked car
    taken = drive([(0, 1100), (60, 1100), (66, 1900)])
    left_on = drive([(52, 300), (60, 1100), (120, 1100)], tid=2)
    assert said([taken, left_on]) == []
    assert len(stands([taken, left_on], 300.0)) == 1


def test_the_next_car_in_the_same_spot_is_another_visit():
    first = drive([(10, 100), (20, 1100), (60, 1100), (70, 1900)])
    after = drive([(65, 100), (75, 1100), (120, 1100), (130, 1900)], tid=2)
    assert said([first, after]) == [("stopped", 20), ("left", 60), ("stopped", 75), ("left", 120)]


def test_a_car_cut_by_the_edge_of_the_picture_needs_a_smaller_move():
    t = np.arange(20, 60, 0.2)
    x1 = np.interp(t, [20, 22], [1840, 1785])
    box = np.stack([x1, np.full_like(t, 435), np.minimum(x1 + 200, 1919), np.full_like(t, 530)], axis=1)
    car = Track(1, "vehicle", t, box)
    assert [(s.came, s.went) for s in join(pieces([car]))] == [(False, False)]
    assert [(s.came, s.went) for s in join(pieces([car], frame=(1920, 1080)))] == [(True, False)]


def found(*tracks, length=300.0, score=0.9):
    """What the detector found, when these boxes are all there was to see."""
    rows = [np.column_stack([np.round(t.times, 6), np.full((len(t.times), 1), 2.0), np.full((len(t.times), 1), score), t.boxes]) for t in tracks]
    return Detections(np.concatenate(rows), np.round(np.arange(0, length + 1e-6, 0.2), 6))


def looked(followed, *there):
    """The log when the spots are looked at too; ``there``: what the detector found."""
    return [(e["event"], round(e["time_s"])) for e in stops_and_leaves(followed, EVERYWHERE, 300.0, spots=Spots(found(*there)))]


def test_lost_soon_after_it_began_to_move_did_leave_if_its_spot_is_empty():
    car = drive([(10, 100), (20, 1100), (60, 1100), (61, 1140)])  # nobody follows it any further
    assert said([car]) == [("stopped", 20)]
    assert looked([car], car) == [("stopped", 20), ("left", 60)]
    still_there = drive([(61, 1100), (120, 1100)])
    assert looked([car], car, still_there) == [("stopped", 20)]


def test_lost_without_moving_says_nothing():
    car = drive([(10, 100), (20, 1100), (60, 1100)])  # hidden behind something, perhaps
    assert looked([car], car) == [("stopped", 20)]


def test_seen_only_for_the_last_bit_of_driving_up_did_arrive_if_the_spot_was_empty():
    car = drive([(19, 1060), (20, 1100), (60, 1100)])
    assert said([car]) == []
    assert looked([car], car) == [("stopped", 20)]
    assert looked([car], car, drive([(0, 1100), (19, 1100)])) == []


def test_nothing_leaves_a_spot_that_still_holds_a_vehicle():
    taken = drive([(0, 1100), (60, 1100), (66, 1900)])  # its number runs off with a car passing in front
    parked = drive([(0, 1100), (299, 1100)])
    assert said([taken]) == [("left", 60)]
    assert looked([taken], taken, parked) == []


def test_the_spot_is_not_judged_past_the_end_of_the_video():
    car = drive([(10, 100), (20, 1100), (298, 1100), (299, 1140)])
    assert looked([car], car) == [("stopped", 20)]


YARD = {"size": [2000, 1100], "places": [{"name": "yard", "type": "area", "look_for": ["vehicle"],
                                          "polygon": [[0, 0], [2000, 0], [2000, 1100], [0, 1100]]}]}


def cut(a, b, tid, bottom, left=1824):
    """A car half out of the picture at the right edge; ``bottom``: (time, y) of the lowest part seen of it."""
    t = np.arange(a, b + 1e-6, 0.2)
    y = np.interp(t, *zip(*bottom, strict=True))
    return Track(tid, "vehicle", t, np.stack([np.full_like(t, left), np.full_like(t, 440), np.full_like(t, 1920), y], axis=1))


def at_the_edge(*tracks):
    return [(round(s.start), round(s.end), s.came, s.went)
            for s in join(pieces(list(tracks), frame=(1920, 1080), spots=Spots(found(*tracks))))]


def test_a_person_in_front_of_a_car_at_the_edge_does_not_make_it_come_and_go():
    before = cut(0, 8, 1, [(0, 528), (5, 528), (7, 500), (8, 500)])  # its lower part is hidden, then all of it
    after = cut(18, 40, 2, [(18, 528)])
    assert at_the_edge(before, after) == [(0, 40, False, False)]


def test_a_car_at_the_edge_that_does_go_is_still_written():
    car = cut(0, 40, 1, [(0, 528), (38, 528), (40, 500)])
    assert [e[2:] for e in at_the_edge(car)] == [(False, True)]
    next_one = drive([(45, 1500), (50, 1870), (90, 1870)], tid=2)  # seen driving up, so it is another car
    assert at_the_edge(car, next_one)[0][2:] == (False, True)


def test_a_car_at_the_edge_still_there_in_the_last_pictures_did_not_go():
    assert at_the_edge(cut(0, 300, 1, [(0, 528), (292.4, 528), (292.6, 505), (300, 505)])) == [(0, 300, False, False)]


def diary(*clips, paused=None):
    """(start, end, arrived, departed) of every visit; ``clips``: (start on the clock, tracks)."""
    events = [(c0, c0 + 300.0, json.loads(json.dumps(stand_events(YARD, tracks, paused)))) for c0, tracks in clips]
    return [(round(v["start_s"]), round(v["end_s"]), v["arrived"], v["departed"])
            for v in stand_visits(YARD, join_clips(events))]


def test_moving_up_in_between_is_one_visit():
    assert diary((0, [drive([(10, 100), (20, 900), (60, 900), (64, 1300), (90, 1300), (100, 100)])])) == [(20, 90, True, True)]


def test_standing_again_much_later_is_another_visit():
    moved = [(10, 100), (20, 900), (60, 900), (75, 1900), (100, 1900), (110, 100)]
    assert diary((0, [drive(moved)])) == [(20, 60, True, True), (75, 100, True, True)]


def test_a_visit_across_two_clips_is_one():
    a, b = drive([(280, 100), (290, 900), (299.8, 900)]), drive([(0, 900), (50, 900), (60, 1900)])
    assert diary((0, [a]), (300, [b])) == [(290, 350, True, True)]


def test_seen_neither_coming_nor_going_needs_a_minute():
    assert diary((0, [drive([(100, 900), (140, 900)])])) == []
    assert diary((0, [drive([(100, 900), (180, 900)])])) == [(100, 180, False, False)]


def test_nothing_comes_or_goes_while_the_camera_turns():
    parked = drive([(0, 900), (100, 900), (104, 1500)])  # the picture moves, not the car
    assert diary((0, [parked]), paused=[(103.0, 150.0)]) == [(0, 100, False, False)]


def test_no_visits_of_vehicles_without_an_area_for_them():
    people = {"places": [YARD["places"][0] | {"look_for": ["person"]}]}
    assert stand_events(people, [drive([(10, 100), (20, 1100), (60, 1100)])]) == []


def test_the_diary_follows_a_vehicle_the_detector_is_unsure_of():
    car = drive([(10, 100), (20, 1100), (60, 1100), (70, 100)])
    faint = json.loads(json.dumps(stand_events(YARD, found(car, score=0.45))))
    got = stand_visits(YARD, join_clips([(0, 300.0, faint)]))
    assert [(v["arrived"], v["departed"]) for v in got] == [(True, True)]
    assert abs(got[0]["start_s"] - 20) <= 1 and abs(got[0]["end_s"] - 60) <= 1


def test_the_diary_does_not_look_at_spots_while_the_camera_is_turned():
    car = drive([(10, 100), (20, 1100), (100, 1100)])
    events = stand_events(YARD, found(car), [(101.0, 200.0)])
    assert [(e["came"], e["went"]) for e in events] == [(True, False)]
