import numpy as np
import pytest

from scenelog.tracking import Detections
from scenelog.which import follow, place, shown

SIZE = (1920, 1080)


def dets(rows):
    r = np.array(sorted(rows), float).reshape(-1, 7)
    return Detections(r, np.unique(r[:, 0]))


def one(k, x, y=400, w=200, h=100, score=0.8, cls=2):
    """A sighting in the k-th picture, five a second."""
    return [k / 5, cls, score, x, y, x + w, y + h]


def passing(n=30, step=20, skip=()):
    return [one(k, 100 + step * k) for k in range(n) if k not in skip]


def tenths(path):
    return [round(t * 5) for t, _ in path]


def test_a_vehicle_is_followed_from_four_seconds_before_to_six_after():
    path = follow(dets(passing(n=80)), 8.0, [900, 400, 1100, 500], SIZE)
    assert tenths(path) == list(range(20, 71)) and all(b[0] == 100 + 20 * round(t * 5) for t, b in path)


def test_nothing_is_marked_when_the_vehicle_is_not_found_at_its_moment():
    assert follow(dets(passing()), 2.0, [900, 800, 1100, 900], SIZE) == []
    assert follow(dets(passing(skip=range(8, 13))), 2.0, [300, 400, 500, 500], SIZE) == []  # seen, but not close enough to the moment
    assert follow(dets([]), 2.0, [300, 400, 500, 500], SIZE) == []
    assert follow(dets([[k / 5, 0, 0.9, 300, 400, 500, 500] for k in range(20)]), 2.0, [300, 400, 500, 500], SIZE) == []  # a person


def test_a_picture_in_which_two_fit_equally_well_is_left_out():
    rows = [one(k, 300) for k in range(20) if k != 12] + [one(12, 270), one(12, 335)]
    assert tenths(follow(dets(rows), 2.0, [300, 400, 500, 500], SIZE)) == [k for k in range(20) if k != 12]


def test_one_vehicle_found_twice_is_not_a_rival():
    rows = [one(k, 300) for k in range(20)] + [one(k, 305, score=0.6, cls=7) for k in range(20)]
    assert len(follow(dets(rows), 2.0, [300, 400, 500, 500], SIZE)) == 20


def test_the_mark_does_not_jump_to_the_one_beside_it_when_the_vehicle_is_hidden():
    rows = [one(k, 300) for k in range(12)] + [one(k, 380) for k in range(20)]  # the neighbour lies half over it
    assert tenths(follow(dets(rows), 1.0, [300, 400, 500, 500], SIZE))[-1] == 11


def test_a_box_that_grows_over_a_neighbour_is_left_out():
    rows = [one(k, 300) for k in range(20) if k != 12] + [one(k, 510, w=120) for k in range(20) if k != 12] + [one(12, 300, w=330)]
    assert tenths(follow(dets(rows), 2.0, [300, 400, 500, 500], SIZE)) == [k for k in range(20) if k != 12]
    alone = [one(k, 300) for k in range(20) if k != 12] + [one(12, 300, w=330)]
    assert len(follow(dets(alone), 2.0, [300, 400, 500, 500], SIZE)) == 20  # nothing was swallowed: it is only a larger box


def merging(wide=(240, 290, 350, 410), beside=range(10)):
    """A vehicle with another one beside it; then one box for both, larger in small steps; then only the other one."""
    return ([one(k, 300) for k in range(10)] + [one(k, 510, w=120) for k in beside] + [one(k, 300, w=w) for k, w in enumerate(wide, 10)]
            + [one(k, 480 + 30 * (k - 14), y=390) for k in range(14, 22)])


def test_a_box_that_grows_over_a_neighbour_in_small_steps_does_not_take_the_mark_along():
    assert tenths(follow(dets(merging()), 1.0, [300, 400, 500, 500], SIZE)) == list(range(11))  # until the other one is in the box


def test_what_was_beside_it_before_the_moment_is_remembered_after_it():
    rows = merging(beside=range(8))  # at the moment itself, in the 9th picture, the neighbour is not found
    assert {11, 12}.isdisjoint(tenths(follow(dets(rows), 1.8, [300, 400, 500, 500], SIZE)))


def test_a_box_much_larger_than_a_second_ago_ends_the_mark_only_beside_another_vehicle():
    small = [one(k, 640, y=440, w=90, h=50) for k in range(22)]  # too small a neighbour to count as taken in
    rows = [r for r in merging(beside=()) if r[0] < 2.8] + small
    assert tenths(follow(dets(rows), 1.0, [300, 400, 500, 500], SIZE))[-1] == 12
    assert tenths(follow(dets([r for r in rows if r[3] != 640]), 1.0, [300, 400, 500, 500], SIZE))[-1] == 13


def test_a_vehicle_that_comes_closer_or_into_the_picture_keeps_its_mark():
    closer = [one(k, 900 - 6 * k, 400 - 2 * k, 100 + 12 * k, 50 + 6 * k) for k in range(25)] + [one(k, 1400) for k in range(25)]
    assert len(follow(dets(closer), 2.0, closer[10][3:7], SIZE)) == 25
    enters = [one(k, 0, w=60 + 40 * k) for k in range(8)] + [one(k, 330, w=100) for k in range(8)]
    assert len(follow(dets(enters), 0.8, [0, 400, 220, 500], SIZE)) >= 7


def test_after_a_second_without_a_sure_sighting_it_is_not_looked_for_any_more():
    assert tenths(follow(dets(passing(skip=range(16, 20))), 2.0, [300, 400, 500, 500], SIZE))[-1] == 29  # 1.0 second
    path = follow(dets(passing(skip=[*range(3, 8), *range(16, 21)])), 2.0, [300, 400, 500, 500], SIZE)
    assert tenths(path) == list(range(8, 16))  # 1.2 seconds, both ways


def test_a_vehicle_half_out_of_the_picture_is_followed_by_the_part_that_shows():
    rows = [one(k, 1700 + 10 * k, w=300) for k in range(20)]
    path = follow(dets(rows), 2.0, [1800, 400, 2100, 500], SIZE)
    assert len(path) == 20 and all(b[2] == 1920 for t, b in path if t >= 1.0)


def test_between_two_sightings_the_mark_moves_smoothly():
    a, b, c = np.array([0.0, 0, 100, 50]), np.array([60.0, 0, 160, 50]), np.array([500.0, 0, 600, 50])
    path = [(1.0, a), (1.6, b), (2.4, c)]
    assert place(path, 1.0)[0] == 0 and place(path, 1.2)[0] == pytest.approx(20) and place(path, 1.6)[0] == 60
    assert place(path, 1.7)[0] == 60 and place(path, 2.0) is None and place(path, 2.35)[0] == 500  # 0.8 seconds is too long to guess
    assert place(path, 0.91)[0] == 0 and place(path, 0.85) is None and place(path, 2.49)[0] == 500 and place(path, 2.55) is None
    assert place([], 1.0) is None


def test_two_that_land_on_the_same_box_are_both_left_out():
    still, comes = np.array([500.0, 0, 600, 50]), np.array([100.0, 0, 200, 50])
    marks = [([(0.0, still), (0.6, still)], "1"), ([(0.0, comes), (0.6, still)], "2")]
    assert [n for _, n in shown(marks, 0.0)] == ["1", "2"] and shown(marks, 0.6) == []
    assert [n for _, n in shown([marks[0], ([], "2")], 0.6)] == ["1"]
