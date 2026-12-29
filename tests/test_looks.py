import numpy as np
import pytest

from scenelog.app import day, spreadsheet
from scenelog.looks import Crop, best_moments, clearness, colour_of, enlarge, follow, in_front, kind_of, paint, paint_seen
from scenelog.names import Namer
from scenelog.store import Store
from scenelog.tracking import Detections


def dets(rows):
    r = np.array(rows, float)
    return Detections(r, np.unique(r[:, 0]))


def passing(cls=2, y=100, **at):
    """A vehicle moving 60 dots a fifth of a second, five times a second."""
    return [[k / 5, cls, 0.8, 100 + 60 * k, y, 260 + 60 * k, y + 100] for k in range(at.get("n", 20))]


def test_a_moving_vehicle_is_followed_both_ways():
    path = follow(dets(passing()), 2.0, [700, 100, 860, 200])
    assert [round(s.t, 1) for s in path] == [round(k / 5, 1) for k in range(20)]


def test_another_vehicle_further_away_is_not_followed():
    path = follow(dets(passing() + [[k / 5, 7, 0.9, 1500, 600, 1800, 800] for k in range(20)]), 2.0, [700, 100, 860, 200])
    assert all("truck" not in s.votes for s in path)


def test_the_clearest_moment_is_whole_and_not_hidden():
    rows = [[0.0, 2, 0.9, 0, 100, 200, 200], [0.2, 2, 0.9, 20, 100, 220, 200], [0.4, 2, 0.9, 40, 100, 240, 200],
            [0.2, 7, 0.9, 60, 120, 260, 300]]  # at 0.0 cut by the edge, at 0.2 behind a truck
    d = dets(rows)
    path = [s for s in follow(d, 0.2, [20, 100, 220, 200])]
    assert best_moments(path, clearness(path, d, (1920, 1080)), 1)[0].t == pytest.approx(0.4)


def test_no_vehicle_there_gives_nothing():
    assert follow(dets(passing()), 2.0, [1500, 900, 1600, 1000]) == []


def test_the_surest_look_names_the_kind():
    assert kind_of([{"car": 0.6, "truck": 0.3}, {"car": 0.2, "truck": 0.9}]) == ("truck", 0.9)
    assert kind_of([{}, {}]) == (None, 0.0)


def test_enlarging_keeps_the_vehicle_in_the_middle():
    f = np.zeros((1080, 1920, 3), np.uint8)
    f[100:200, 0:200] = 255
    c = enlarge(f, [0, 100, 200, 200])
    x1, y1, x2, y2 = c.box
    assert (x1 + x2) / 2 == pytest.approx(320) and (y1 + y2) / 2 == pytest.approx(320)
    assert not c.real[320, 5] and c.real[320, 320] and c.picture[320, 320].min() == 255


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "scenelog.db")
    rec = s.recording(s.camera("Gate", {"places": []}), "2026-12-28", 100.0, 200.0,
                      [{"name": "a", "start_s": 100.0, "end_s": 200.0, "video": str(tmp_path / "a.mp4"), "dets": str(tmp_path / "a.npz")}])
    line = {"place": "gate", "kind": "crossing", "direction": "in", "what": "vehicle", "start_s": 110.0, "detail": {"box": [1, 2, 3, 4]}}
    s.save_entries(rec, [line, line | {"what": "person", "start_s": 120.0}])
    s.rec, s.line = rec, line
    yield s
    s.close()


def test_only_vehicles_wait_for_a_name_and_only_once(store):
    [i] = store.unnamed()
    store.save_look(i, [9, 9, 9, 9], {"kind": "bus"})  # the line is about another moment by now
    assert store.unnamed() == [i]
    store.save_look(i, [1, 2, 3, 4], {"kind": "bus", "near": {"clip_s": 12.5, "box": [5, 6, 7, 8]}})
    assert store.unnamed() == [i]  # named before colours were: looked at once more
    store.save_look(i, [1, 2, 3, 4], {"kind": "bus", "near": {"clip_s": 12.5, "box": [5, 6, 7, 8]}, "colour": None, "numbers": {}})
    assert store.unnamed() == []
    assert (store.moment(i)["t"], store.moment(i)["box"]) == (10.0, [1, 2, 3, 4])
    assert (store.moment(i, near=True)["t"], store.moment(i, near=True)["box"]) == (12.5, [5, 6, 7, 8])


def test_a_name_stays_when_a_live_day_is_written_again(store):
    [i] = store.unnamed()
    store.save_look(i, [1, 2, 3, 4], {"kind": "truck"})
    store.save_entries(store.rec, [store.line])
    assert store.unnamed() == [] and store.diary()[0]["detail"]["look"]["kind"] == "truck"
    store.save_entries(store.rec, [store.line | {"detail": {"box": [50, 2, 60, 4]}}])
    assert store.unnamed() == [i]


def test_a_colour_is_said_only_when_sure_enough():
    assert colour_of({"colour": "red", "numbers": {"sure": 0.5}}) == "red"
    assert colour_of({"colour": "red", "numbers": {"sure": 0.49}}) is None
    assert colour_of({"kind": "car"}) is None and colour_of({}) is None and colour_of(None) is None


def test_the_diary_and_the_spreadsheet_say_the_colour(store):
    [i] = store.unnamed()
    store.save_look(i, [1, 2, 3, 4], {"kind": "truck", "near": {}, "colour": "red", "numbers": {"sure": 0.8}})
    said = {e["what"]: (e["sort"], e["colour"]) for e in day(store, "Gate", "2026-12-28")["entries"]}
    assert said == {"vehicle": ("truck", "red"), "person": (None, None)}
    assert "gate,truck,red,crossing" in spreadsheet(store, "Gate", "2026-12-28").decode()


def test_without_its_video_a_vehicle_stays_a_vehicle(store, tmp_path):
    assert Namer(tmp_path / "scenelog.db", tmp_path / "none.onnx").name_all(store) == 0
    assert len(store.unnamed()) == 1


def painted(bgr, road=110):
    """A vehicle of one colour on a grey road, with a dark window and dark wheels."""
    p = np.full((640, 640, 3), road, np.uint8)
    p[180:460, 90:550] = bgr
    p[195:270, 150:490] = p[410:460, 130:220] = p[410:460, 420:510] = 25
    return [Crop(p, np.ones((640, 640), bool), (90, 180, 550, 460))]


@pytest.mark.parametrize("bgr, name", [((225, 225, 225), "white or silver"), ((38, 36, 36), "dark"), ((40, 35, 170), "red")])
def test_plain_colours_are_named(bgr, name):
    said, numbers = paint(painted(bgr))
    assert said == name and 0.5 < numbers["sure"] <= 1


def test_nothing_of_the_paint_in_the_picture_gives_no_colour():
    c = painted((225, 225, 225))[0]
    assert paint([Crop(c.picture, np.zeros((640, 640), bool), c.box)]) == (None, {})


def behind(bgr, front, share):
    """The looks at a painted vehicle, whole and without its left ``share``, where another one of colour ``front`` stands."""
    c = painted(bgr)[0]
    p, real, x = c.picture.copy(), c.real.copy(), 90 + int(460 * share)
    p[180:, :x], real[180:, :x] = front, False
    return [Crop(p, c.real, c.box)], [Crop(p, real, c.box)]


WHITE, DARK, RED = (225, 225, 225), (38, 36, 36), (40, 35, 170)


def test_the_colour_of_the_vehicle_in_front_is_not_said():
    whole, showing = behind(DARK, WHITE, 0.65)
    assert paint(whole)[0] == "white or silver" and paint(whole)[1]["sure"] >= 0.5  # the mistake
    assert paint_seen(whole, showing) == (None, {})


def test_too_little_of_the_paint_gives_no_colour():
    assert paint_seen(*behind(WHITE, WHITE, 0.8)) == (None, {})


def test_a_half_hidden_vehicle_keeps_its_colour_when_what_shows_agrees():
    whole, showing = behind(RED, RED, 0.4)
    said, numbers = paint_seen(whole, showing)
    assert said == "red" and numbers["sure"] == max(paint(whole)[1]["sure"], paint(showing)[1]["sure"])


def test_only_what_is_nearer_stands_in_front():
    box = [100, 100, 300, 200]
    near, far, twice = [150, 120, 400, 260], [50, 60, 200, 150], [98, 100, 300, 204]
    d = dets([[0.0, 2, 0.9, *b] for b in (box, near, far, twice)])
    assert in_front(box, d, 0.0).tolist() == [near]


def test_what_others_cover_is_left_out():
    c = enlarge(np.zeros((1080, 1920, 3), np.uint8), [800, 400, 1000, 500], [[700, 300, 900, 600]])
    assert not c.real[320, 300] and c.real[320, 340]
