from scenelog.scene import join_clips, visits


def stay(start, end, box, entered=False, left=False):
    return {"place": "bay", "type": "area", "event": "stay", "kind": "vehicle", "time_s": start, "start": start,
            "end": end, "duration": end - start, "entered": entered, "left": left, "track_ids": [1],
            "box": box, "end_box": box}


B = [100, 100, 200, 200]


def test_visit_flags_from_block_edges():
    ev = join_clips([(0, 300, [stay(0.4, 300.2, B), stay(100, 250, [500, 100, 600, 200])])])
    v = visits(ev, 0, 300)
    assert [(x["arrived"], x["departed"]) for x in v] == [(False, False), (True, True)]


def test_parked_car_dropping_out_is_one_visit():
    ev = join_clips([(0, 300, [stay(0.4, 120, B), stay(200, 300.2, B)])])
    v = visits(ev, 0, 300)
    assert len(v) == 1 and not v[0]["arrived"] and not v[0]["departed"]


def test_clips_that_overlap_a_moment_are_joined():
    ev = join_clips([(0, 300, [stay(200, 300.2, B)]), (300, 600, [stay(0.4, 400, B)])])
    v = visits(ev, 0, 600)
    assert len(v) == 1 and v[0]["start_s"] == 200 and v[0]["end_s"] == 700


def test_car_that_drove_out_of_frame_is_not_joined_to_a_later_car():
    gone = stay(0.4, 120, [600, 300, 800, 400])
    gone["end_box"] = [-90, 300, 110, 400]  # drove off the left edge
    passer = stay(200, 300.2, [-80, 300, 120, 400])
    v = visits(join_clips([(0, 300, [gone, passer])]), 0, 300)
    assert len(v) == 2 and v[0]["departed"] and v[0]["end_s"] == 120


def moving(start, end, box, start_move, end_move, end_box=None, left=False):
    s = stay(start, end, box, left=left)
    s.update(start_move=start_move, end_move=end_move, end_box=end_box or box)
    return s


def test_car_first_seen_standing_still_gets_no_arrival_time():
    # parked car first detected 22 s in, not moving: its arrival was not seen
    v = visits(join_clips([(0, 300, [moving(22, 300.2, B, 2.0, 1.0)])]), 0, 300, seen_move=0.2)
    assert len(v) == 1 and not v[0]["arrived"] and v[0]["arrival_not_seen"]


def test_car_driving_in_keeps_its_arrival_time():
    v = visits(join_clips([(0, 300, [moving(60, 300.2, B, 30.0, 1.0)])]), 0, 300, seen_move=0.2)
    assert v[0]["arrived"] and not v[0]["arrival_not_seen"]


def test_car_hidden_in_place_near_the_end_gets_no_departure_time():
    # a passing car hides it; its box shifts a little but it never drives off
    v = visits(join_clips([(0, 300, [moving(0.4, 260, B, 1.0, 40.0, [110, 100, 190, 200])])]), 0, 300,
               seen_move=0.2)
    assert not v[0]["departed"] and v[0]["departure_not_seen"]


def test_car_driving_off_the_frame_edge_keeps_its_departure_time():
    v = visits(join_clips([(0, 300, [moving(0.4, 200, B, 1.0, 900.0, [-80, 300, 120, 400])])]), 0, 300,
               seen_move=0.2)
    assert v[0]["departed"] and not v[0]["departure_not_seen"]


def test_short_stays_are_not_visits():
    ev = join_clips([(0, 300, [stay(100, 130, B)])])
    assert visits(ev, 0, 300) == []
