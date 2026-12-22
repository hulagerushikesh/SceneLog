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


def test_short_stays_are_not_visits():
    ev = join_clips([(0, 300, [stay(100, 130, B)])])
    assert visits(ev, 0, 300) == []
