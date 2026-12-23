import datetime as dt

import numpy as np

from scenelog.areas import Area, area_stays
from scenelog.events import Track
from scenelog.phone import _rotation, _started, parts


def test_an_hour_is_twelve_five_minute_parts():
    p = parts(3600.0)
    assert len(p) == 12 and p[0] == (0.0, 300.0) and p[-1] == (3300.0, 300.0)


def test_a_last_scrap_joins_the_part_before():
    p = parts(3605.0)
    assert len(p) == 12 and p[-1] == (3300.0, 305.0)


def test_sideways_phone_video_is_turned():
    assert _rotation({"side_data_list": [{"rotation": -90}]}) == 270
    assert _rotation({"tags": {"rotate": "90"}}) == 90
    assert _rotation({}) == 0


def test_iphone_start_time_is_local():
    t = _started({"tags": {"com.apple.quicktime.creationdate": "2026-12-28T17:05:09+0530"}}, {})
    assert t == dt.datetime(2026, 12, 28, 17, 5, 9)


def test_no_start_time_is_none():
    assert _started({}, {}) is None


def test_area_stay_knows_whether_it_moved_at_its_ends():
    sq = Area("bay", ((0, 0), (1000, 0), (1000, 1000), (0, 1000)))
    t = np.arange(0, 60, 0.2)
    x = np.where(t < 10, 100 + 40 * t, 500.0)  # drives in for 10 s, then parks
    boxes = np.stack([x - 50, np.full_like(t, 400), x + 50, np.full_like(t, 500)], axis=1)
    s = area_stays([Track(1, "vehicle", t, boxes)], sq)[0]
    assert s.start_move > 300 and s.end_move < 1
