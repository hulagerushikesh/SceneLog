import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from scenelog import stream

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from pretend_camera import Camera  # noqa: E402

LOGIN = "guest:made up/1"


@pytest.fixture(scope="module")
def film(tmp_path_factory):
    """Six seconds, one picture darker after another, as a camera would send them."""
    import imageio_ffmpeg

    from scenelog.media import H264

    out = tmp_path_factory.mktemp("film") / "cam.h264"
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=6",
                        "-c:v", *H264, "-bf", "0", "-g", "30", "-pix_fmt", "yuv420p", "-f", "h264", str(out)])
    assert r.returncode == 0
    return out


@pytest.fixture
def camera(film):
    cam = Camera(0, film, login=LOGIN)
    threading.Thread(target=cam.serve_forever, daemon=True).start()
    yield cam
    cam.dead.set()
    cam.shutdown()
    cam.server_close()


def full(cam, name="guest", word="made up/1"):
    return stream.address(f"rtsp://127.0.0.1:{cam.port}/one", name, word)


@pytest.mark.parametrize("bad", ["", "http://1.2.3.4/x", "rtsp://", "rtsp://a b/x", "rtsp://a/x\nfile '/etc/hosts'", "rtsp://a:99999/x", "rtsp://:554/x"])
def test_an_address_that_cannot_work_is_refused(bad):
    with pytest.raises(stream.StreamProblem) as e:
        stream.address(bad)
    assert not any(x in str(e.value) for x in ("1.2.3.4", "/etc", "99999"))


def test_odd_characters_in_a_login_do_no_harm():
    got = stream.address("rtsp://cam.local/a'b", "me", "p@ss'/: w\n")
    assert got == "rtsp://me:p%40ss%27%2F%3A%20w%0A@cam.local/a%27b"
    with pytest.raises(stream.StreamProblem):
        stream.address("rtsp://a:b@cam/x", "me", "c")


def test_one_picture_and_plain_reasons_without_the_address(camera):
    assert stream.one_picture(full(camera)).shape == (360, 640, 3)
    with pytest.raises(stream.StreamProblem, match="refused the name or password") as e:
        stream.one_picture(full(camera, word="wrong"))
    assert "127.0.0.1" not in str(e.value)


def test_nobody_there(film):
    with pytest.raises(stream.StreamProblem, match="does not answer"):
        stream.one_picture("rtsp://127.0.0.1:1/one")


def test_pictures_come_with_the_right_time_and_video_is_kept(camera, tmp_path, capfd):
    c = stream.Connection(full(camera), (320, 180), tmp_path / "cam-1", 2.0)
    ps = subprocess.run(["ps", "-axww", "-o", "command="], capture_output=True, text=True).stdout
    mine = [x for x in ps.splitlines() if str(tmp_path) in x]  # what any other program can read about it
    assert mine and not any("made%20up" in x or "127.0.0.1" in x for x in mine)
    first = c.next(10.0)  # on a busy laptop the camera can take a while to start
    assert first
    got, end = [first], time.time() + 9
    while time.time() < end and (p := c.next(4.0)):
        got.append(p)
    parts = c.parts()
    c.close()
    parts += c.last_parts()
    assert len(got) > 30 and np.allclose(np.diff([t for t, _ in got]), 0.2) and c.dropped == 0
    assert abs(time.time() - (c.start + got[-1][0])) < 5
    assert len(parts) >= 3 and all(p.stat().st_size > 0 for p, _, _ in parts) and not list(tmp_path.glob("*.csv"))
    assert parts[0][1] < 0.1 and all(abs(a[2] - b[1]) < 0.1 for a, b in zip(parts, parts[1:], strict=False))
    assert "made%20up" not in capfd.readouterr().err


def test_a_cut_ends_the_connection_and_says_why(camera, tmp_path):
    c = stream.Connection(full(camera), (320, 180), tmp_path / "cam-1", 2.0)
    assert c.next(10.0)
    camera.dead.set()
    until = time.time() + 15
    while not c.ended and time.time() < until:
        c.next(0.5)
    assert c.ended and c.why() in {s for _, s in stream.REASONS} | {"The camera stopped sending pictures"}
    c.close()
