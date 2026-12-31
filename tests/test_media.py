import cv2
import numpy as np
import pytest

from scenelog.media import context_box, corners, draw_mark, near_path, write_clip, write_thumb


class OneFrame:
    """A stand-in for an open video that always gives the same picture."""

    def __init__(self, frame):
        self.frame = frame

    def set(self, *_):
        pass

    def read(self):
        return self.frame is not None, self.frame


def test_the_close_up_is_little_more_than_the_box_and_inside_the_picture():
    x1, y1, x2, y2 = context_box((500, 400, 700, 500), 1920, 1080, near=True)
    assert x1 <= 500 and x2 >= 700 and y1 <= 400 and y2 >= 500 and x2 - x1 < 260
    assert context_box((500, 400, 700, 500), 1920, 1080)[2] - context_box((500, 400, 700, 500), 1920, 1080)[0] >= 560
    x1, y1, x2, y2 = context_box((-100, 900, 200, 1100), 1920, 1080, near=True)  # half out of view
    assert x1 == 0 and y2 <= 1080 and x2 - x1 <= 360


def test_a_close_up_is_made_with_the_picture_and_heads_are_blurred_in_both(tmp_path):
    rng = np.random.default_rng(0)
    frame = rng.integers(0, 255, (1080, 1920, 3), np.uint8)
    out, plain = tmp_path / "v_1_2.jpg", tmp_path / "w_1_2.jpg"
    box = (900, 400, 1000, 640)
    assert write_thumb(OneFrame(frame), 1.0, box, lambda f, t: [box], out)
    assert write_thumb(OneFrame(frame), 1.0, box, lambda f, t: [], plain)
    for a, b in ((out, plain), (near_path(out), near_path(plain))):
        a, b = cv2.imread(str(a)), cv2.imread(str(b))
        assert a.shape == b.shape and np.abs(a.astype(int) - b).max() > 60  # the head is no longer the same
    assert not write_thumb(OneFrame(None), 1.0, box, lambda f, t: [], tmp_path / "x.jpg")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["v_1_2.jpg", "v_1_2.near.jpg", "w_1_2.jpg", "w_1_2.near.jpg"]


def striped(path, fps, seconds=20):
    """A video that says its own time: a bright bar that is as far along the picture as the video has played."""
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (640, 360))
    for i in range(int(seconds * fps)):
        frame = np.zeros((360, 640, 3), np.uint8)
        frame[:, :int(640 * i / fps / seconds)] = 255
        out.write(frame)
    out.release()
    return cv2.VideoCapture(str(path))


@pytest.mark.parametrize("said", [None, 30.0])  # some cameras say a higher rate than they give
@pytest.mark.parametrize("fps", [5, 8, 10, 12.5, 15, 25, 30])
def test_a_clip_plays_in_real_time_whatever_the_rate_of_its_video(tmp_path, fps, said):
    cap = striped(tmp_path / "in.mp4", fps)
    write_clip(cap, said or fps, 5.0, 15.0, lambda f, t: [], [], tmp_path / "out.mp4")
    clip = cv2.VideoCapture(str(tmp_path / "out.mp4"))
    times = []
    while (got := clip.read())[0]:
        times.append((got[1][270, :, 0] > 127).sum() / got[1].shape[1] * 20)
    assert clip.get(cv2.CAP_PROP_FPS) == 10 and 100 <= len(times) <= 101
    assert max(abs(t - (5 + i / 10)) for i, t in enumerate(times)) <= 1 / fps + 0.1


def test_pictures_a_camera_dropped_do_not_shorten_the_clip(tmp_path):
    class Dropped:
        """Ten a second, but nothing between 7 and 10 seconds."""
        times = [i / 10 for i in range(50, 160) if not 70 < i < 100]
        now = -1

        def set(self, *_):
            pass

        def get(self, what):
            return {cv2.CAP_PROP_POS_MSEC: self.times[self.now] * 1000, cv2.CAP_PROP_FRAME_WIDTH: 640, cv2.CAP_PROP_FRAME_HEIGHT: 360}[what]

        def read(self):
            self.now += 1
            return True, np.full((360, 640, 3), 40 if self.times[self.now] < 8 else 200, np.uint8)

    write_clip(Dropped(), 10.0, 5.0, 15.0, lambda f, t: [], [], tmp_path / "out.mp4")
    clip, light = cv2.VideoCapture(str(tmp_path / "out.mp4")), []
    while (got := clip.read())[0]:
        light.append(got[1].mean() > 120)
    assert 100 <= len(light) <= 101 and 49 <= light.index(True) <= 51  # the picture before the gap stays until there is a new one


def marked(box, w=960, h=540, number="", ground=128):
    img = np.full((h, w, 3), ground, np.uint8)
    draw_mark(img, box, number)
    return img


def test_the_corners_are_white_on_black_and_leave_the_vehicle_free():
    for ground in (0, 128, 255):
        img = marked((300, 200, 500, 300), ground=ground)
        assert (img[194, 294:310] == 255).all() and (img[191, 296:310] == 0).all() and (img[197, 300:310] == 0).all()  # white, black on both sides
        assert (img[202:298, 302:498] == ground).all() and (img[194, 380:420] == ground).all()  # nothing on it, and only corners


@pytest.mark.parametrize("box", [(-50, 200, 60, 300), (900, -20, 1000, 60), (850, 500, 940, 560), (-50, -50, 1000, 600), (940, 200, 1000, 300), (400, 0, 430, 20)])
def test_the_corners_stay_inside_the_picture(box):
    x1, y1, x2, y2 = corners(box, 960, 540)
    assert x1 >= 4 and y1 >= 4 and x2 <= 955 and y2 <= 535 and x2 - x1 >= 40
    assert (marked(box, number="2") == 255).any()


def test_a_small_vehicle_gets_wider_corners_and_one_that_hardly_shows_gets_none():
    x1, _, x2, _ = corners((300, 200, 318, 216), 960, 540)
    assert (x1, x2) == (289, 329)
    for box in ((-90, 200, 15, 300), (300, 535, 400, 600), (300, 200, 315, 300)):
        assert corners(box, 960, 540) is None and (marked(box) == 128).all()


def test_each_number_is_drawn_in_a_black_square_at_the_corner():
    for box, top in (((300, 200, 500, 300), 162), ((300, 5, 500, 300), 4)):  # above it, or inside at the top of the picture
        square = marked(box, number="1")[top + 2:top + 30, 298:324]
        assert 0.6 < (square == 0).mean() < 0.98 and (square > 200).any()
    assert (marked((300, 200, 500, 300), number="1") != marked((300, 200, 500, 300), number="2")).any()


def pictures_of(path):
    clip, out = cv2.VideoCapture(str(path)), []
    while (got := clip.read())[0]:
        out.append(got[1])
    return out


def test_a_clip_is_only_marked_where_the_vehicle_was_seen_and_is_the_same_without_marks(tmp_path):
    cap, path = striped(tmp_path / "in.mp4", 10), [(8.0, np.array([400.0, 200, 500, 300])), (8.6, np.array([460.0, 200, 560, 300]))]
    for name, more in (("old", ()), ("none", ([],)), ("empty", ([([], "")],)), ("marked", ([(path, "")],))):
        write_clip(cap, 10, 5.0, 15.0, lambda f, t: [], [], tmp_path / f"{name}.mp4", *more)
    old, new = pictures_of(tmp_path / "old.mp4"), pictures_of(tmp_path / "marked.mp4")
    for same in ("none", "empty"):
        assert all((a == b).all() for a, b in zip(old, pictures_of(tmp_path / f"{same}.mp4"), strict=True))
    seen = [i / 10 + 5 for i, (a, b) in enumerate(zip(old, new, strict=True)) if np.abs(a.astype(int) - b).max() > 100]
    assert (min(seen), max(seen)) == (pytest.approx(7.9), pytest.approx(8.7))  # not before it appears, and not after it is gone
    left = [np.argmax((new[i][294, 540:, 0] > 150)) for i in (30, 33, 36)]
    assert left[0] < left[1] < left[2]


def test_a_mark_is_drawn_after_the_heads_are_blurred(tmp_path, monkeypatch):
    done = []
    monkeypatch.setattr("scenelog.media.blurred", lambda frame, people: done.append("blur") or frame)
    monkeypatch.setattr("scenelog.media.draw_mark", lambda *a: done.append("mark"))
    write_clip(striped(tmp_path / "in.mp4", 10, 2), 10, 0.0, 0.3, lambda f, t: [], [], tmp_path / "out.mp4", [([(0.0, np.zeros(4)), (0.4, np.zeros(4))], "")])
    assert done == ["blur", "mark"] * (len(done) // 2) and done
