import numpy as np

from scenelog.events import RuleConfig, Track, motion_states, propose

FPS = 5.0
FRAME = (1920, 1080)


def car_track(tid, xs, y=500.0, w=200.0, h=100.0):
    xs = np.asarray(xs, float)
    t = np.arange(len(xs)) / FPS
    boxes = np.stack([xs, np.full_like(xs, y), xs + w, np.full_like(xs, y + h)], axis=1)
    return Track(tid, "vehicle", t, boxes)


def person_track(tid, t0, n, x=700.0, y=480.0, dx=0.0):
    t = t0 + np.arange(n) / FPS
    xs = x + dx * np.arange(n)
    boxes = np.stack([xs, np.full(n, y), xs + 40, np.full(n, y + 120)], axis=1)
    return Track(tid, "person", t, boxes)


def moving_then_still(move_s=6.0, still_s=10.0, speed_px_s=150.0, x0=200.0):
    n_move, n_still = int(move_s * FPS), int(still_s * FPS)
    xs = list(x0 + speed_px_s * np.arange(n_move) / FPS)
    xs += [xs[-1]] * n_still
    return xs


def test_still_car_is_still_and_moving_car_is_moving():
    cfg = RuleConfig()
    still = car_track(1, [600.0] * 50)
    moving = car_track(2, 200 + 150 * np.arange(50) / FPS)
    assert (motion_states(still, cfg)[5:-5] == -1).all()
    assert (motion_states(moving, cfg)[5:-5] == 1).all()


def test_vehicle_stop_found_near_the_moment_it_stops():
    track = car_track(1, moving_then_still(move_s=6, still_s=10))
    cands = propose([track], FRAME, clip_len_s=16)
    kinds = [c.kind for c in cands]
    assert kinds == ["vehicle_stops"]
    assert abs(cands[0].time_s - 6.0) < 1.5


def test_vehicle_start_found_when_reversed():
    xs = moving_then_still(move_s=6, still_s=10)[::-1]
    cands = propose([car_track(1, xs)], FRAME, clip_len_s=16)
    assert [c.kind for c in cands] == ["vehicle_starts"]
    assert abs(cands[0].time_s - 10.0) < 1.5


def test_slowing_without_stopping_is_ignored():
    # Drives at 150 px/s, slows to 40 px/s (still "moving" for a 200 px car), speeds up.
    speeds = [150] * 30 + [40] * 15 + [150] * 30
    xs = list(200 + np.cumsum(np.array(speeds) / FPS))
    cands = propose([car_track(1, xs)], FRAME, clip_len_s=len(xs) / FPS)
    assert not [c for c in cands if c.kind == "vehicle_stops"]


def test_stop_needs_some_standing_still():
    cfg = RuleConfig(min_still_s=3.0)
    xs = moving_then_still(move_s=6, still_s=1.0)
    xs += list(xs[-1] + 150 * np.arange(1, 30) / FPS)
    cands = propose([car_track(1, xs)], FRAME, clip_len_s=len(xs) / FPS, cfg=cfg)
    assert not [c for c in cands if c.kind == "vehicle_stops"]


def test_person_appearing_next_to_parked_car_is_exit_candidate():
    car = car_track(1, [600.0] * 100)  # parked for 20 s
    person = person_track(2, t0=8.0, n=20, x=700.0, dx=8.0)  # walks away
    cands = propose([car, person], FRAME, clip_len_s=20)
    exits = [c for c in cands if c.kind == "person_exits_vehicle"]
    assert len(exits) == 1
    assert exits[0].person_track_id == 2 and exits[0].vehicle_track_id == 1
    assert abs(exits[0].time_s - 8.0) < 1e-6


def test_person_vanishing_next_to_parked_car_is_enter_candidate():
    car = car_track(1, [600.0] * 100)
    person = person_track(2, t0=2.0, n=20, x=500.0, dx=8.0)  # walks to the car
    cands = propose([car, person], FRAME, clip_len_s=20)
    enters = [c for c in cands if c.kind == "person_enters_vehicle"]
    assert len(enters) == 1
    assert abs(enters[0].time_s - (2.0 + 19 / FPS)) < 1e-6


def test_person_far_from_any_car_gives_nothing():
    car = car_track(1, [600.0] * 100)
    person = person_track(2, t0=8.0, n=20, x=1500.0, y=100.0)
    cands = propose([car, person], FRAME, clip_len_s=20)
    assert not [c for c in cands if c.kind.startswith("person_")]


def test_person_at_picture_edge_gives_nothing():
    car = car_track(1, [0.0] * 100)
    person = person_track(2, t0=8.0, n=20, x=5.0)
    cands = propose([car, person], FRAME, clip_len_s=20)
    assert not [c for c in cands if c.kind.startswith("person_")]


def test_person_next_to_moving_car_gives_nothing():
    car = car_track(1, 200 + 150 * np.arange(100) / FPS)
    person = person_track(2, t0=8.0, n=20, x=200 + 150 * 8.0 + 50)
    cands = propose([car, person], FRAME, clip_len_s=20)
    assert not [c for c in cands if c.kind.startswith("person_")]


def test_tracks_cut_by_video_start_or_end_are_ignored():
    car = car_track(1, [600.0] * 100)
    at_start = person_track(2, t0=0.0, n=20, x=700.0)
    at_end = person_track(3, t0=15.0, n=25, x=700.0)  # ends at 19.8 s of 20 s
    cands = propose([car, at_start, at_end], FRAME, clip_len_s=20)
    assert not [c for c in cands if c.kind == "person_exits_vehicle" and c.person_track_id == 2]
    assert not [c for c in cands if c.kind == "person_enters_vehicle" and c.person_track_id == 3]


PICKUP = RuleConfig(rejoin_s=8.0, rejoin_heights=2.0, rejoin_vehicle=True, max_end_speed=0.75, vehicle_margin=0.1)


def test_person_who_stops_at_the_door_and_vanishes_gets_in():
    car = car_track(1, [600.0] * 100)
    walk = list(500.0 + 8.0 * np.arange(15)) + [612.0] * 10  # walks up, stands, vanishes
    t = 2.0 + np.arange(len(walk)) / FPS
    xs = np.asarray(walk)
    person = Track(2, "person", t, np.stack([xs, np.full_like(xs, 480.0), xs + 40, np.full_like(xs, 600.0)], axis=1))
    enters = [c for c in propose([car, person], FRAME, 20, PICKUP) if c.kind == "person_enters_vehicle"]
    assert len(enters) == 1


def test_person_walking_behind_a_car_is_not_getting_in():
    car = car_track(1, [600.0] * 100)
    before = person_track(2, t0=2.0, n=20, x=500.0, dx=8.0)  # still walking when hidden
    after = person_track(3, t0=7.0, n=20, x=760.0, dx=8.0)  # comes out on the other side
    cands = propose([car, before, after], FRAME, 20, PICKUP)
    assert not [c for c in cands if c.kind in ("person_enters_vehicle", "person_exits_vehicle")]
