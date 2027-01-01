"""The files a CCTV recorder saves: made here in a few seconds, none is from a real recorder."""
import datetime as dt
import http.client
import importlib.util
import io
import json
import os
import re
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np
import pytest

import scenelog.app as appmod
from scenelog import phone
from scenelog.media import pictures_from, write_clip, write_thumb
from scenelog.phone import BROKEN_CLOCK, NO_LENGTH, _start, video_facts
from scenelog.runner import Runner
from scenelog.setup import SAME_TIME, VIDEO, SetupProblem, at_once, scene_from, videos
from scenelog.store import Store
from scenelog.tracking import frames

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS, BITS = 320, 180, 10, 10
NINE = dt.datetime(2026, 12, 20, 9, 0, 0)
PLACE = {"type": "area", "name": "bay", "polygon": [[10, 10], [300, 10], [300, 170], [10, 170]], "look_for": ["vehicle"]}


def ffmpeg(*args, data=None) -> None:
    import imageio_ffmpeg

    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", *map(str, args)], input=data, capture_output=True)
    assert r.returncode == 0, r.stderr.decode()


def numbered(n: int) -> bytes:
    """``n`` pictures that say which one they are: a row of black and white blocks is its number."""
    out = np.full((n, H, W, 3), 90, np.uint8)
    out[:, :32] = np.random.default_rng(1).integers(60, 120, (n, 32, W, 3))  # something that moves, as in a real video
    for i in range(n):
        for b in range(BITS):
            out[i, 40:140, b * 32:b * 32 + 32] = 235 if i >> b & 1 else 20
    return out.tobytes()


def number(frame) -> int:
    grey = cv2.resize(frame, (W, H)).mean(axis=2)
    return sum(1 << b for b in range(BITS) if grey[60:120, b * 32 + 10:b * 32 + 22].mean() > 128)


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """A folder with a 20 second video and the same one as other files."""
    d = tmp_path_factory.mktemp("made")
    ffmpeg("-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", FPS, "-i", "-", "-c:v", "libx264", "-g", FPS, "-bf", 0,
           "-pix_fmt", "yuv420p", d / "base.mp4", data=numbered(20 * FPS))
    return d


def as_dav(src: Path, out: Path, start: dt.datetime, codec: str = "h264", fps: int = FPS) -> Path:
    """Write ``src`` the way a recorder's .dav is laid out: every picture with the recorder's own clock."""
    raw = out.with_suffix(f".{codec}")
    ffmpeg("-i", src, "-c:v", *(["copy"] if codec == "h264" else ["libx265", "-x265-params", "keyint=10:bframes=0:log-level=error"]), "-f", codec if codec == "h264" else "hevc", raw)
    data, pics, cur, key, seen = raw.read_bytes(), [], b"", False, False
    at = [m.start() for m in re.finditer(b"\0\0\1", data)] + [len(data)]
    for a, b in zip(at, at[1:]):
        n = data[a:b]
        t = n[3] & 31 if codec == "h264" else n[3] >> 1 & 63
        picture = t in (1, 5) if codec == "h264" else t < 32
        if seen and (not picture or n[4 if codec == "h264" else 5] & 128):
            pics.append((cur, key))
            cur, key, seen = b"", False, False
        cur += b"\0" + n.rstrip(b"\0")
        if picture:
            seen, key = True, key or (t == 5 if codec == "h264" else 16 <= t <= 21)
    pics.append((cur, key))
    with open(out, "wb") as f:
        for i, (pic, key) in enumerate(pics):
            t = start + dt.timedelta(seconds=i // fps)
            clock = (t.year - 2000) << 26 | t.month << 22 | t.day << 17 | t.hour << 12 | t.minute << 6 | t.second
            more = bytes([0x81, 0, 2 if codec == "h264" else 12, fps, 0x82, 0, 0, 0]) + struct.pack("<HH", W, H) if key else b""
            size = 32 + len(more) + len(pic)
            f.write(b"DHAV" + bytes([0xFD if key else 0xFC, 0, 0, 0]) + struct.pack("<III", i, size, clock)
                    + struct.pack("<H", i * 1000 // fps & 0xFFFF) + bytes([len(more), 0]) + more + pic + b"dhav" + struct.pack("<I", size))
    raw.unlink()
    return out


# ---- day and time ----

@pytest.mark.parametrize("name, says", [
    ("NVR_ch1_main_20261220090000_20261220100000.dav", NINE),
    ("ch01_20261220_090000.mp4", NINE),
    ("Yard 2026-12-20 09-00-00.avi", NINE),
    ("yard_2026.12.20_09.00.00.avi", NINE),
    ("00000000120261220090000123.mp4", None),  # a long number, not a day
    ("20261345_090000 20261220_090000.mp4", NINE),  # the first is no date
    ("20260230090000.mp4", None),
    ("20090101_090000.mp4", None),  # before such files were named so: a clock that was never set
    ("20991220_090000.mp4", None),
    ("2026-12-20.mp4", None),
    ("20-12-2026 09-00-00.mp4", None),  # the day first is not guessed
    ("yard-20261220T033000Z.mp4", None),  # world time, not the camera's clock
    ("20261220T033000.123Z_ch1.mp4", None),
    ("GMT20261220-033000_Recording.mp4", None),
    ("UTC 2026-12-20 03-30-00_20261220090000.mp4", None),  # which of the two is which is not guessed either
    ("2026-12-20 03-30-00 utc.mp4", None),
    ("20261220_090000_Zone 2.mp4", NINE),
])
def test_the_day_and_time_in_a_files_name(name, says):
    assert _start({}, {}, name) == ((says, "name") if says else (None, ""))


def test_the_surest_start_wins():
    name = "VID_20261220_100000.mov"
    apple = {"tags": {"com.apple.quicktime.creationdate": "2026-12-20T09:00:00+0530", "creation_time": "2026-12-21T00:00:00Z"}}
    assert _start(apple, {}, name) == (NINE, "file")
    clock = {"kind": "dhav", "start": (NINE - dt.datetime(1970, 1, 1)).total_seconds()}
    assert _start(clock, {}, name) == (NINE, "recorder")
    assert _start(clock | {"start": 60.0}, {}, name) == (NINE.replace(hour=10), "name")  # a recorder whose clock was never set
    assert _start({"tags": {"creation_time": "2026-12-21T00:00:00Z"}}, {}, name)[1] == "name"
    assert _start({"tags": {"creation_time": "1970-01-01T00:00:00Z"}}, {}, "a.mov") == (None, "")
    ahead = (dt.datetime.now() + dt.timedelta(days=3)).strftime("%Y%m%d_%H%M%S")
    assert _start({}, {}, f"{ahead}.mp4") == (None, "")


@pytest.mark.parametrize("codec", ["h264", "hevc"])
def test_a_dav_file_is_read_on_the_recorders_clock(made, tmp_path, codec):
    f = video_facts(str(as_dav(made / "base.mp4", tmp_path / "ch1.dav", NINE, codec)))
    assert (f.started, f.started_from, f.width, f.height, f.trouble) == (NINE, "recorder", W, H, "")
    assert f.duration_s == pytest.approx(20, abs=1.1)
    (v,) = videos(tmp_path)
    assert (v["started"], v["started_from"], v["size"]) == ("2026-12-20T09:00:00", "recorder", [W, H])
    cap = cv2.VideoCapture(str(tmp_path / "ch1.dav"))
    for t in (0.0, 3.3, 11.0, 17.6):
        assert abs(number(next(pictures_from(cap, t))[1]) - t * FPS) <= 2, t


# ---- what cannot be put on a clock ----

def add(folder: Path, src: Path, name: str):
    up = appmod.Setup(folder / "in", folder / "views", folder / "stills", None)
    with open(src, "rb") as f:
        return up.take(name, 1_700_000_000_000, src.stat().st_size, f.read)


def test_files_that_cannot_be_used_say_so(made, tmp_path):
    base = made / "base.mp4"
    ffmpeg("-i", base, "-c", "copy", "-f", "h264", tmp_path / "raw.h264")
    (tmp_path / "cut.mp4").write_bytes(base.read_bytes()[:base.stat().st_size // 2])
    # a clock that jumps 13 hours in the middle, as when a recorder's clock is set while it records
    for part, ahead in (("a", 0), ("b", 13 * 3600)):
        ffmpeg("-i", base, "-c", "copy", "-output_ts_offset", ahead, "-f", "mpegts", tmp_path / f"{part}.ts")
    (tmp_path / "jump.ts").write_bytes((tmp_path / "a.ts").read_bytes() + (tmp_path / "b.ts").read_bytes())
    for src, name, says in (("raw.h264", "raw.mp4", NO_LENGTH), ("cut.mp4", "cut.mp4", "cut off while copying"), ("jump.ts", "jump.ts", BROKEN_CLOCK)):
        with pytest.raises(appmod.Problem, match=re.escape(says)):
            add(tmp_path, tmp_path / src, name)
    assert not list((tmp_path / "in").iterdir())  # nothing of them is kept
    assert add(tmp_path, tmp_path / "a.ts", "a.ts") == "a.ts"


def test_a_file_that_is_here_already_is_still_heard_to_its_end(made, tmp_path):
    """A browser whose sending is cut short says the copying failed, though nothing did."""
    src = made / "base.mp4"
    assert add(tmp_path, src, "a.mp4") == "a.mp4"
    up = appmod.Setup(tmp_path / "in", tmp_path / "views", tmp_path / "stills", None)
    with open(src, "rb") as f:
        assert up.take("a.mp4", 1_700_000_000_000, src.stat().st_size, f.read) == "a.mp4" and f.read() == b""


def test_world_time_in_the_name_gives_way_to_the_files_own_tag():
    tag = {"tags": {"creation_time": "2026-12-20T03:30:00Z"}}
    here = dt.datetime(2026, 12, 20, 3, 30, tzinfo=dt.UTC).astimezone().replace(tzinfo=None)
    assert _start(tag, {}, "GMT20261220-033000_Recording.mp4") == (here, "file")


@pytest.mark.parametrize("ending, second_s, good", [
    ("ts", 4 * 3600, False), ("ts", 0, False), ("ts", 80, False),  # hours ahead, back to the start, a break of a minute
    ("mpg", 4 * 3600, False), ("mpg", 0, False), ("ts", 20, True), ("ts", 23, True)])  # follows on, or nearly
def test_two_pieces_glued_together_with_two_clocks(made, tmp_path, ending, second_s, good):
    kind = {"ts": ["-c", "copy", "-f", "mpegts"], "mpg": ["-r", 25, "-c:v", "mpeg2video", "-b:v", "1M", "-f", "mpeg"]}[ending]
    for part, ahead in (("a", 0), ("b", second_s)):
        ffmpeg("-i", made / "base.mp4", *kind, "-output_ts_offset", ahead, tmp_path / part)
        assert not video_facts(str(tmp_path / part)).trouble
    both = tmp_path / f"both.{ending}"
    both.write_bytes((tmp_path / "a").read_bytes() + (tmp_path / "b").read_bytes())
    assert video_facts(str(both)).trouble == ("" if good else BROKEN_CLOCK)


def test_a_changing_picture_rate_is_no_broken_clock(uneven, tmp_path):
    ffmpeg("-i", uneven[0], "-c", "copy", "-f", "mpegts", tmp_path / "u.ts")
    assert not video_facts(str(tmp_path / "u.ts")).trouble
    ffmpeg("-i", uneven[0], "-c", "copy", "-output_ts_offset", 95430, "-f", "mpegts", tmp_path / "day.ts")
    assert not video_facts(str(tmp_path / "day.ts")).trouble  # the clock of a .ts starts again after 26 and a half hours


def test_a_still_dark_video_is_taken_and_a_jump_in_any_file_is_not(made, tmp_path):
    ffmpeg("-f", "lavfi", "-i", "color=black:s=320x180:r=10:d=30", "-c:v", "libx264", "-g", 300, tmp_path / "dark.mp4")
    assert phone._ask(str(tmp_path / "dark.mp4"))["format"]["kbit"] < phone.LEAST_KBIT
    assert not video_facts(str(tmp_path / "dark.mp4")).trouble
    ffmpeg("-i", made / "base.mp4", "-vf", "settb=1/1000,setpts='(N/10+if(gte(N,100),40000,0))*1000'", "-fps_mode", "passthrough",
           "-c:v", "libx264", tmp_path / "far.mkv")
    assert video_facts(str(tmp_path / "far.mkv")).trouble == BROKEN_CLOCK


def test_the_page_and_the_server_take_the_same_files():
    page = (ROOT / "src/scenelog/app_page.html").read_text()
    offered = re.search(r'accept="video/\*,([^"]+)" multiple', page)[1].split(",")
    checked = re.search(r"/\\\.\(([a-z0-9|]+)\)\$/i\.test\(file\.name\)", page)[1].split("|")
    assert set(offered) == {f".{c}" for c in checked} == VIDEO


# ---- the picture of the moment ----

def old_way(cap, t):
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
    return cap.read()


def test_an_ordinary_video_gives_the_same_picture_as_before(made):
    a, b = (cv2.VideoCapture(str(made / "base.mp4")) for _ in "ab")
    for t in [0.0, 0.05, *np.arange(0.2, 20.6, 0.7), 19.9, 19.95, 20.0, 25.0]:
        ok, frame = old_way(a, t)
        coming = pictures_from(b, t)
        got = next(coming, None)
        assert ok == (got is not None) and (not ok or np.array_equal(frame, got[1])), t
        for _ in range(3):  # and what follows is the same too
            ok, frame = a.read()
            got = next(coming, None)
            assert ok == (got is not None) and (not ok or np.array_equal(frame, got[1])), t


class Lands:
    """A video of one picture a tenth of a second whose jumps land ``off`` seconds late."""

    def __init__(self, off):
        self.off, self.i, self.jumps = off, 0, []

    def set(self, what, ms):
        self.jumps.append(ms / 1000)
        self.i = round((ms / 1000 + self.off) * 10) if ms else 0

    def get(self, what):
        return 10.0 if what == cv2.CAP_PROP_FPS else (self.i - 1) * 100.0

    def read(self):
        self.i += 1
        return (True, self.i - 1) if 0 < self.i <= 300 else (False, None)


@pytest.mark.parametrize("off, jumps, shows", [(0, 1, 100), (0.2, 1, 102), (3.0, 3, 100), (-3.0, 1, 100), (50.0, 5, 100)])
def test_a_jump_that_lands_wrong_is_made_good(off, jumps, shows):
    cap = Lands(off)
    coming = pictures_from(cap, 10.0)
    assert next(coming) == (shows / 10, shows) and next(coming)[1] == shows + 1
    assert len(cap.jumps) == jumps


@pytest.fixture(scope="module")
def uneven(made):
    """Ten pictures a second, then two, then ten again: picture i is from the time ``when(i)``."""
    f = made / "uneven.mkv"
    when = "if(lt(N,50),N/10,if(lt(N,70),5+(N-50)/2,15+(N-70)/10))"
    ffmpeg("-i", made / "base.mp4", "-vf", f"settb=1/1000,setpts='({when})*1000'", "-fps_mode", "passthrough", "-c:v", "libx264", "-g", 10, "-bf", 0, f)
    return f, lambda i: i / 10 if i < 50 else 5 + (i - 50) / 2 if i < 70 else 15 + (i - 70) / 10


def test_where_the_picture_rate_changes_the_moment_is_still_right(uneven, tmp_path):
    f, when = uneven
    cap, worst = cv2.VideoCapture(str(f)), 0.0
    for t in (2.0, 5.2, 9.3, 14.9, 16.0, 20.0, 27.0):
        i = number(next(pictures_from(cap, t))[1])
        assert when(i) - 0.2 <= t <= when(i + 1) + 0.2, t  # that picture was on the screen then
        worst = max(worst, abs(when(number(old_way(cap, t)[1])) - t))
        assert write_thumb(cap, t, (0, 0, W, H), [], tmp_path / "t.jpg")
    assert worst > 2  # the jump alone is far off here


def test_a_clip_of_a_changing_picture_rate_shows_its_own_moments(uneven, tmp_path):
    f, when = uneven
    cap = cv2.VideoCapture(str(f))
    write_clip(cap, cap.get(cv2.CAP_PROP_FPS), 14.0, 20.0, [], [], tmp_path / "c.mp4")
    clip, seen = cv2.VideoCapture(str(tmp_path / "c.mp4")), []
    while (got := clip.read())[0]:
        seen.append(number(got[1]))
    assert len(seen) == pytest.approx(61, abs=1)
    for k, i in enumerate(seen):
        assert when(i) - 0.25 <= 14 + k / 10 <= when(i + 1) + 0.25, k


# ---- a file that was cut off ----

def test_a_cut_off_file_is_watched_only_to_its_real_end(made, tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("phone_run", ROOT / "scripts/phone_run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)

    def detect(video, detector, info, squares, start, length, fps, ref):  # only how far the pictures go
        n = sum(1 for _ in frames(video, fps, (W, H), start, length))
        return {"rows": np.zeros((0, 7)), "frame_times": start + np.arange(n) / fps, "view_times": np.zeros(0), "view_scores": np.zeros(0)}

    monkeypatch.setattr(run, "detect_part", detect)
    monkeypatch.setattr(run, "make_detector", lambda p: None)
    (tmp_path / "scene.json").write_text(json.dumps(scene_from({"camera": "Yard", "places": [PLACE]}, (W, H))))
    video = tmp_path / "20261220_090000.mkv"

    def read(out):
        monkeypatch.setattr(sys, "argv", ["x", "--scene", str(tmp_path / "scene.json"), "--video", str(video), "--out", str(tmp_path / out),
                                          "--newer", "none", "--part-min", "0.2"])
        assert run.main() == 0
        return json.loads((tmp_path / out / "run.json").read_text())

    ffmpeg("-i", made / "base.mp4", "-c", "copy", video)
    whole = read("whole")
    assert whole["seconds"] == pytest.approx(20, abs=0.1) and "stops_early" not in whole and whole["started"] == "2026-12-20 09:00:00"
    video.write_bytes(video.read_bytes()[:video.stat().st_size // 2])
    assert video_facts(str(video)).duration_s == pytest.approx(20, abs=0.1)  # what the file still says
    cut = read("cut")
    assert 5 < cut["seconds"] < 15 and cut["stops_early"]


@pytest.mark.parametrize("seconds, says", [(40, "40 seconds"), (430, "7 min"), (7500, "2 h 5 min")])
def test_the_person_is_told_that_a_file_stops_early(tmp_path, monkeypatch, seconds, says):
    store, out = Store(tmp_path / "s.db"), tmp_path / "out"
    job = store.add_job(store.camera("Yard", {"places": [], "rules": []}), {"places": [], "rules": []}, "a.mkv", "2026-12-20 09:00:00")
    (tmp_path / "fake.py").write_text("import json, pathlib, sys\nout = pathlib.Path(sys.argv[sys.argv.index('--out') + 1])\n"
        "(out / 'all_events.json').write_text(json.dumps({'camera': 'Yard', 'date': '2026-12-20', 'clips': ['c'], 'events': []}))\n"
        "(out / 'visits.json').write_text(json.dumps({'visits': []}))\n"
        f"(out / 'run.json').write_text(json.dumps({{'seconds': {seconds}, 'paused': [], 'stops_early': True}}))\n")
    monkeypatch.setattr("scenelog.runner.LOOK_S", 0.02)
    r = Runner(tmp_path / "s.db", out, tmp_path / "fake.py")
    r.start()
    try:
        till = time.time() + 10
        while (now := next(j for j in store.jobs() if j["id"] == job))["state"] not in ("done", "failed"):
            assert time.time() < till
            time.sleep(0.02)
    finally:
        r.close()
    assert (now["state"], now["note"]) == ("done", f"The file stops after {says}, before its end")


# ---- several files of one camera ----

@pytest.fixture
def yard(tmp_path, monkeypatch):
    """Setup with files that say what the test wants: name -> (start, seconds, size)."""
    files = {"b.dav": (NINE + dt.timedelta(hours=1), 3600.0, (W, H)), "a.dav": (NINE, 3600.0, (W, H)), "c.dav": (NINE + dt.timedelta(hours=2), 3600.0, (W, H))}

    def facts(path):
        start, seconds, size = files[path.name]
        if seconds is None:
            raise ValueError("no video in this file")
        return phone.VideoFacts(str(path), *size, seconds, "h264", 25.0, False, 0, False, start, trouble="" if seconds else NO_LENGTH)

    monkeypatch.setattr(appmod, "facts_of", facts)
    monkeypatch.setattr(appmod, "picture", lambda p, at: np.zeros((H, W, 3), np.uint8))
    up = appmod.Setup(tmp_path / "in", tmp_path / "views", tmp_path / "stills", None)
    store = Store(tmp_path / "s.db")

    def save(first, *more, **extra):
        for n in files:
            (tmp_path / "in" / n).write_bytes(b"x")
        return up.save(store, {"video": first, "camera": "Yard", "places": [PLACE], "existing": extra.pop("existing", False), "more": [{"video": v} | ({"started": extra[v[0]]} if v[0] in extra else {}) for v in more]})
    return store, files, save


def test_several_files_are_put_in_line_the_oldest_first(yard):
    store, _, save = yard
    first = save("b.dav", "c.dav", "a.dav", "c.dav", "b.dav")  # two of them chosen twice
    jobs = sorted(store.jobs(), key=lambda j: j["id"])
    assert [(Path(j["video"]).name, j["started"]) for j in jobs] == [
        ("a.dav", "2026-12-20 09:00:00"), ("b.dav", "2026-12-20 10:00:00"), ("c.dav", "2026-12-20 11:00:00")]
    assert first == jobs[0]["id"] and len(store.cameras()) == 1
    assert len({json.dumps(j["scene"]["places"]) for j in jobs}) == 1


def test_every_file_is_compared_with_its_own_picture(yard, monkeypatch):
    """A view from nine in the morning says little about nine in the evening."""
    store, _, save = yard
    light, asked = {"a.dav": 40, "b.dav": 120, "c.dav": 200}, []

    def picture(p, at):
        asked.append((p.name, at))
        out = np.zeros((H, W, 3), np.uint8)
        out[:, :light[p.name]] = 255
        return out

    monkeypatch.setattr(appmod, "picture", picture)
    save("a.dav", "b.dav", "c.dav")
    views = {Path(j["video"]).name: np.load(j["scene"]["home_view"]) for j in store.jobs()}
    assert sorted(asked) == [("a.dav", 0.0), ("b.dav", 60.0), ("c.dav", 60.0)]
    assert not any(np.array_equal(views[x], views[y]) for x, y in ("ab", "bc", "ac") for x, y in ((f"{x}.dav", f"{y}.dav"),))
    assert store.cameras()[0]["scene"]["home_view"] == next(j["scene"]["home_view"] for j in store.jobs() if j["video"].endswith("a.dav"))


def test_a_time_moved_on_the_page_is_kept(yard):
    store, _, save = yard
    save("a.dav", "b.dav", b="2026-12-20T10:30:00")
    assert sorted(j["started"] for j in store.jobs()) == ["2026-12-20 09:00:00", "2026-12-20 10:30:00"]


@pytest.mark.parametrize("bad, says", [
    ((NINE + dt.timedelta(minutes=58), 3600.0, (W, H)), SAME_TIME),
    ((NINE + dt.timedelta(minutes=10), 60.0, (W, H)), SAME_TIME),  # inside another one
    ((NINE + dt.timedelta(hours=5), 3600.0, (704, 576)), "c.dav has another picture size. Add it by itself"),
    ((None, 3600.0, (W, H)), "c.dav does not say when it was filmed. Add it by itself"),
    ((NINE + dt.timedelta(hours=5), 0.0, (W, H)), f"c.dav: {NO_LENGTH}"),
    ((NINE + dt.timedelta(hours=5), None, (W, H)), "c.dav: SceneLog cannot read this file"),
])
def test_one_wrong_file_and_nothing_is_kept(yard, bad, says):
    store, files, save = yard
    files["c.dav"] = bad
    with pytest.raises(SetupProblem, match=re.escape(says)):
        save("a.dav", "b.dav", "c.dav")
    assert not store.jobs() and not store.cameras()


def test_files_may_run_a_little_into_each_other(yard):
    store, files, save = yard
    files["c.dav"] = (NINE + dt.timedelta(minutes=59, seconds=5), 3600.0, (W, H))
    save("a.dav", "c.dav")
    assert len(store.jobs()) == 2


@pytest.mark.parametrize("a_s, b_from, b_s, both", [
    (3600, 3540, 3600, False), (3600, 3539, 3600, True), (60, 0, 60, True), (60, 30, 60, False), (60, 29, 60, True),
    (40, 21, 40, False), (40, 10, 10, True), (10, 2, 3600, True), (10, 6, 3600, False), (60, 300, 60, False)])
def test_when_two_files_are_from_the_same_time(a_s, b_from, b_s, both):
    a, b = (NINE, float(a_s)), (NINE + dt.timedelta(seconds=b_from), float(b_s))
    assert at_once(a, b) == at_once(b, a) == both
    page = (ROOT / "src/scenelog/app_page.html").read_text()  # and the page says the same
    code = re.search(r"^const atOnce = .*?^};", page, re.S | re.M)[0]
    v = [{"started": t.isoformat(), "seconds": s, "size": [W, H]} for t, s in (a, b)]
    r = subprocess.run(["node", "-e", f"const utc = t => Date.parse(`${{t}}Z`);{code}console.log(atOnce(...{json.dumps(v)}))"], capture_output=True, text=True)
    assert r.stdout.strip() == str(both).lower(), r.stderr


def read(store, day="2026-12-20"):
    """As if every video in line had been read."""
    for j in store.jobs():
        t = dt.datetime.fromisoformat(j["started"])
        a = t.hour * 3600 + t.minute * 60
        store.recording(j["camera_id"], day, a, a + 3600, [{"name": f"{day}.phone.{Path(j['video']).stem}", "start_s": a, "end_s": a + 3600, "video": j["video"]}])
        store.update_job(j["id"], state="done")


def test_another_video_of_hours_that_are_there_already_is_refused(yard):
    store, files, save = yard
    files["twin.dav"] = (NINE + dt.timedelta(minutes=30), 3600.0, (W, H))
    save("a.dav")
    says = "Yard already has video from 9:00 am to 10:00 am on 20 December 2026, so twin.dav cannot be added to it"
    for step in ("waiting", "read", "its video deleted"):
        if step == "read":
            read(store)
        if step == "its video deleted":
            store.db.execute("UPDATE recordings SET sources = ?", (json.dumps([{"name": "2026-12-20.phone.a", "start_s": 32400, "end_s": 36000}]),))
        with pytest.raises(SetupProblem, match=re.escape(says)):
            save("twin.dav", existing=True)
        with pytest.raises(SetupProblem, match=re.escape(says)):
            save("c.dav", "twin.dav", existing=True)
        n = len(store.jobs())
        save("a.dav", existing=True)  # the same video again, with another drawing
        assert len(store.jobs()) == n + 1
        store.remove_job(store.jobs()[0]["id"])
    save("b.dav", existing=True)  # the hours after it
    assert len(store.jobs()) == 2
    store.db.execute("UPDATE recordings SET sources = ?", (json.dumps([{"name": f"2026-12-20.phone.{n}", "start_s": s, "end_s": s + 3600} for n, s in (("a", 32400), ("z", 28800))]),))
    with pytest.raises(SetupProblem, match="Yard already has video from 9:00 am"):
        save("a.dav", existing=True)  # its lines are kept with those of other files, whose videos are deleted


# ---- copies nothing uses ----

def test_only_a_copy_that_nothing_uses_can_be_deleted(yard, tmp_path):
    store, _, save = yard
    save("a.dav", "b.dav")
    store.update_job(next(j["id"] for j in store.jobs() if j["video"].endswith("b.dav")), state="failed")
    up, d, outside = appmod.Setup(tmp_path / "in", tmp_path / "views", tmp_path / "stills", None), tmp_path / "in", tmp_path / "mine.dav"
    for p in (outside, d / "notes.txt", d / ".adding-1", d / "read.dav"):
        p.write_bytes(b"x")
    (d / "link.dav").symlink_to(outside)
    store.recording(1, "2026-12-01", 0, 60, [{"name": "r", "start_s": 0, "end_s": 60, "video": str((d / "read.dav").resolve())}])
    for name in ("a.dav", "b.dav", "read.dav", "link.dav", "../mine.dav", str(outside), "notes.txt", ".adding-1", "", ".", "gone.dav"):
        with pytest.raises(SetupProblem):
            up.remove(store, name)
    assert outside.exists() and {p.name for p in d.iterdir()} == {"a.dav", "b.dav", "c.dav", "notes.txt", ".adding-1", "read.dav", "link.dav"}
    up.remove(store, "c.dav")
    assert not (d / "c.dav").exists()
    store.remove_job(next(j["id"] for j in store.jobs() if j["video"].endswith("b.dav")))  # taken out of the line
    assert {p.name for p in up.spare(store)} >= {"b.dav"}


def test_a_copy_is_known_by_the_file_and_not_by_how_its_name_is_written(yard, tmp_path, monkeypatch):
    """A Mac finds Yard.dav under YARD.DAV too, and é written in two ways."""
    store, _, save = yard
    save("a.dav")
    monkeypatch.setattr(appmod, "trouble_with", lambda p: "")
    up = appmod.Setup(tmp_path / "in", tmp_path / "views", tmp_path / "stills", None, tmp_path / "work")
    data = (up.folder / "a.dav").read_bytes()
    for one, two in (("Gate.dav", "GATE.DAV"), ("\u00e9.dav", "e\u0301.dav")):
        names = [up.take(n, 1.7e12, len(data), io.BytesIO(data).read) for n in (one, two)]
        kept = {p.name for p in up.folder.iterdir()} & {one, two}
        assert names == [one, two if len(kept) == 2 else one] and set(names) == kept
        store.add_job(1, {}, str(up.folder / two), "2026-12-25 09:00:00")  # as an earlier version wrote it
        assert not {one, two} & {p.name for p in up.spare(store)}
        for n in (one, two):
            with pytest.raises(SetupProblem):
                up.remove(store, n)
        assert {p.name for p in up.folder.iterdir()} >= kept
    os.link(up.folder / "a.dav", up.folder / "again.dav")
    store.add_job(1, {}, str(up.folder / "a.dav"), "2026-12-25 09:00:00")
    assert "again.dav" not in {p.name for p in up.spare(store)}


def test_when_a_used_file_cannot_be_looked_at_nothing_is_spare(yard, tmp_path, monkeypatch):
    store, _, save = yard
    save("a.dav")
    up = appmod.Setup(tmp_path / "in", tmp_path / "views", tmp_path / "stills", None, tmp_path / "work")
    store.add_job(1, {}, "/elsewhere/x.dav", "2026-12-25 09:00:00")
    assert up.spare(store)  # that one is gone
    look = os.stat

    def stat(p, *a, **k):
        if str(p) == "/elsewhere/x.dav":
            raise PermissionError("not now")
        return look(p, *a, **k)

    monkeypatch.setattr(appmod.os, "stat", stat)
    assert not up.spare(store)


def test_the_page_can_delete_a_copy(made, tmp_path):
    server = appmod.make_server(tmp_path / "s.db", 0, login=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        def ask(method, url, body=None, **headers):
            c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
            c.request(method, url, body, {"X-SceneLog": "1"} | headers)
            r = c.getresponse()
            return r, r.read()

        cookie = {"Cookie": ask("GET", server.page.split(str(server.server_port))[1])[0].headers["Set-Cookie"].split(";")[0]}
        got = json.loads(ask("POST", "/api/add-video", (made / "base.mp4").read_bytes(), **cookie, **{"X-Name": "20261220_090000.mp4"})[1])
        assert got["about"]["started"] == "2026-12-20T09:00:00" and got["about"]["size"] == [W, H]  # known before the next file is copied
        (v,) = json.loads(ask("GET", "/api/videos", **cookie)[1])["videos"]
        assert v["spare"] and v["name"] == got["video"]
        assert ask("POST", "/api/remove-video", json.dumps({"video": "../s.db"}), **cookie)[0].status == 400 and (tmp_path / "s.db").exists()
        assert ask("POST", "/api/remove-video", json.dumps({"video": v["name"]}))[0].status == 401  # not from this window
        assert ask("POST", "/api/remove-video", json.dumps({"video": v["name"]}), **cookie)[0].status == 200
        assert json.loads(ask("GET", "/api/videos", **cookie)[1])["videos"] == []
    finally:
        server.shutdown()
        server.server_close()
