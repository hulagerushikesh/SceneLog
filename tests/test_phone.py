import datetime as dt

import numpy as np
import pytest

from scenelog import phone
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


IPHONE = """Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'IMG_1.MOV':
  Metadata:
    creation_time   : 2026-12-28T11:35:09.000000Z
    com.apple.quicktime.creationdate: 2026-12-28T17:05:09+0530
  Duration: 01:00:05.50, start: 0.000000, bitrate: 8000 kb/s
  Stream #0:0[0x1](und): Audio: aac (LC) (mp4a / 0x6134706D), 44100 Hz, mono, fltp, 96 kb/s (default)
    Metadata:
      handler_name    : Core Media Audio
  Stream #0:1[0x2](und): Video: hevc (Main 10) (hvc1 / 0x31637668), yuv420p10le(tv, bt2020nc/bt2020/arib-std-b67), 1920x1080, 7900 kb/s, 29.98 fps, 30 tbr, 600 tbn (default)
    Metadata:
      creation_time   : 2026-12-28T11:35:09.000000Z
    Side data:
      Display Matrix: rotation of -90.00 degrees
  Stream #0:2[0x3](und): Data: none (mebx / 0x7862656D), 0 kb/s (default)
    Metadata:
      creation_time   : 2001-01-01T00:00:00.000000Z
At least one output file must be specified
"""


def test_a_phone_video_is_described(monkeypatch):
    monkeypatch.setattr(phone, "_ask", lambda p: phone._described(IPHONE))
    f = phone.video_facts("IMG_1.MOV")
    assert (f.width, f.height, f.duration_s, f.codec, f.fps) == (1080, 1920, 3605.5, "hevc", 29.98)
    assert (f.rotation, f.hdr, f.variable_fps, f.started) == (270, True, False, dt.datetime(2026, 12, 28, 17, 5, 9))


def test_a_file_without_video_is_refused():
    with pytest.raises(RuntimeError):
        phone._described("x.txt: Invalid data found when processing input\n")
