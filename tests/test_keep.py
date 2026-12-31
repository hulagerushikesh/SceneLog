import datetime as dt

import pytest

from scenelog import access, keep
from scenelog.store import Store

NOW = dt.datetime(2027, 1, 30, 12, 0)


@pytest.fixture
def place(tmp_path):
    """Two recordings: one video in SceneLog's own folder, one read from somewhere else."""
    path = tmp_path / "scenelog.db"
    s, f = Store(path), keep.Folders.beside(path)
    for d in (f.videos, f.pictures, f.work / "video-1", tmp_path / "elsewhere"):
        d.mkdir(parents=True)
    own, other = f.videos / "IMG_1.mov", tmp_path / "elsewhere/IMG_1_2.mov"
    dets = f.work / "video-1/dets.npz"
    for p in (own, other, dets, f.pictures / "IMG_1_100_1-2-3-4.jpg", f.pictures / "IMG_1_100_1-2-3-4.near.jpg", f.pictures / "IMG_1_100_1-2-3-4.mp4",
              f.pictures / "IMG_1_2_100_1-2-3-4.jpg", f.pictures / "setup_IMG_1_123_60.jpg"):
        p.write_bytes(b"x" * 10)
    cam = s.camera("Yard", {"places": []})
    for date, video, d in (("2026-12-24", own, dets), ("2026-12-25", other, None)):
        r = s.recording(cam, date, 0.0, 3600.0, [{"name": "a", "start_s": 0.0, "end_s": 3600.0, "video": str(video),
                                                  "dets": d and str(d)}])
        s.save_entries(r, [{"place": "bay", "kind": "visit", "start_s": 60.0, "end_s": 90.0, "detail": {"box": [1, 2, 3, 4]}}])
    age(s, 1, 30)
    age(s, 2, 10)
    yield s, f, own, other
    s.close()


def age(store, recording, days):
    with store.db:
        store.db.execute("UPDATE recordings SET added_at = ? WHERE id = ?",
                         ((NOW - dt.timedelta(days=days)).isoformat(timespec="seconds"), recording))


def choose(store, video, lines):
    store.set_setting("keep", keep.checked(video, lines))


def test_nothing_is_deleted_until_someone_has_chosen(place):
    s, f, own, _ = place
    assert keep.delete(s, f, NOW + dt.timedelta(days=9999)) == {"recordings": 0, "videos": 0, "gb": 0.0, "lines": 0, "days": []}
    assert own.exists()


def test_old_video_goes_with_its_pictures_and_the_lines_stay(place):
    s, f, own, other = place
    choose(s, 30, None)
    assert keep.delete(s, f, NOW)["videos"] == 1
    assert not own.exists() and other.exists() and not (f.work / "video-1").exists()
    assert sorted(p.name for p in f.pictures.iterdir()) == ["IMG_1_2_100_1-2-3-4.jpg", "setup_IMG_1_123_60.jpg"]
    assert len(s.diary()) == 2 and s.moment(s.diary()[0]["id"]) is None and s.moment(s.diary()[1]["id"])
    assert keep.delete(s, f, NOW)["recordings"] == 0
    assert [o["what"] for o in access.opened(s)] == ["Deleted old video and pictures"]


def test_a_video_from_elsewhere_is_forgotten_but_never_deleted(place):
    s, f, own, other = place
    choose(s, 5, 15)
    assert keep.delete(s, f, NOW) == {"recordings": 2, "videos": 1, "gb": 0.0, "lines": 1, "days": ["2026-12-24", "2026-12-25"]}
    assert other.exists() and not own.exists()
    assert [o["what"] for o in access.opened(s)][1] == "Deleted old pictures; the video file is kept elsewhere"
    assert [e["date"] for e in s.diary()] == ["2026-12-25"]
    assert not list(f.pictures.glob("IMG*"))


def test_a_link_in_the_folder_does_not_reach_outside(place, tmp_path):
    s, f, own, _ = place
    precious = tmp_path / "elsewhere/precious.mov"
    precious.write_bytes(b"y")
    own.unlink()
    own.symlink_to(precious)
    choose(s, 1, None)
    keep.delete(s, f, NOW)
    assert precious.exists()


def test_a_video_still_in_line_or_shared_with_a_younger_day_is_left(place):
    s, f, own, _ = place
    choose(s, 30, 30)
    job = s.add_job(1, {}, str(own), "2026-12-24 00:00:00")
    assert keep.delete(s, f, NOW)["recordings"] == 0 and own.exists()
    s.update_job(job, state="done")
    r = s.recording(1, "2027-01-29", 0.0, 60.0, [{"name": "b", "start_s": 0.0, "end_s": 60.0, "video": str(own)}])
    age(s, r, 1)
    assert keep.delete(s, f, NOW)["recordings"] == 1 and own.exists()


def test_adding_a_video_again_starts_its_days_again(place):
    s, f, own, _ = place
    choose(s, 30, None)
    s.recording(1, "2026-12-24", 0.0, 3600.0, [{"name": "a", "start_s": 0.0, "end_s": 3600.0, "video": str(own)}])
    assert keep.due(s, keep.chosen(s), f)["video"] == [] and own.exists()


def test_the_diary_cannot_go_before_its_video():
    for v, d in ((30, 7), (None, 30), (0, None), (1.5, None), (True, None), (99999, None)):
        with pytest.raises(ValueError):
            keep.checked(v, d)


def test_the_cleaner_does_it_while_the_app_is_open(place):
    import threading
    import time

    s, f, own, _ = place
    choose(s, 1, None)
    with s.db:
        s.db.execute("UPDATE recordings SET added_at = '2020-01-01T00:00:00'")
    c = keep.Cleaner(s.path, f, threading.Lock())
    c.start()
    for _ in range(100):
        if not own.exists():
            break
        time.sleep(0.05)
    c.close()
    assert not own.exists() and c.trouble is None


def test_an_old_day_of_a_live_camera_goes_whole(place):
    s, f, _, _ = place
    run = f.work / "live-1-2026-12-26-1"
    run.mkdir()
    for n in ("a-0000.mkv", "a-0000.npz", "visits.json"):
        (run / n).write_bytes(b"x" * 10)
    (f.pictures / "a-0000_5_1-2-3-4.jpg").write_bytes(b"x")
    r = s.recording(1, "2026-12-26", 0.0, 60.0, [{"name": "a-0000", "start_s": 0.0, "end_s": 60.0, "video": str(run / "a-0000.mkv"),
                                                  "dets": str(run / "a-0000.npz")}])
    age(s, r, 30)
    choose(s, 30, None)
    keep.delete(s, f, NOW)
    assert not run.exists() and not (f.pictures / "a-0000_5_1-2-3-4.jpg").exists()
    assert {(o["what"], o["about"]) for o in access.opened(s)} >= {("Deleted old video and pictures", "Yard, 2026-12-26")}


def test_removing_a_camera_leaves_others_and_your_own_files(place, tmp_path):
    s, f, own, other = place
    views = tmp_path / "views"
    views.mkdir()
    (views / "yard.npy").write_bytes(b"x")
    s.camera("Yard", {"places": [], "home_view": str(views / "yard.npy")})
    r = s.recording(s.camera("Gate", {"places": []}), "2026-12-24", 0.0, 60.0, [{"name": "a", "start_s": 0.0, "end_s": 60.0}])
    s.save_entries(r, [{"place": "gate", "kind": "crossing", "start_s": 5.0, "end_s": 5.0}])
    ids = {c["name"]: c["id"] for c in map(dict, s.db.execute("SELECT id, name FROM cameras"))}
    s.set_setting("told", [{"camera": i} for i in ids.values()])
    keep.forget_camera(s, f, views, "Yard")
    assert not own.exists() and other.exists() and not (views / "yard.npy").exists() and not list(f.work.iterdir())
    assert [p.name for p in f.pictures.iterdir()] == ["setup_IMG_1_123_60.jpg"]
    assert [c["name"] for c in s.cameras()] == ["Gate"] and [e["camera"] for e in s.diary()] == ["Gate"]
    assert s.setting("told") == [{"camera": ids["Gate"]}]  # nor what was told about it


def test_a_camera_being_read_or_watched_is_not_removed(place, tmp_path):
    s, f, own, _ = place
    cam = s.camera("Yard", {"places": []})
    job = s.add_job(cam, {}, str(own), "2026-12-24 00:00:00")
    with pytest.raises(ValueError, match="still in line"):
        keep.forget_camera(s, f, tmp_path, "Yard")
    s.remove_job(job)
    s.set_live(cam, "rtsp://pretend")
    s.watch(cam, True)
    with pytest.raises(ValueError, match="watching"):
        keep.forget_camera(s, f, tmp_path, "Yard")
    assert own.exists() and s.diary()


@pytest.mark.parametrize("how", ["age", "camera"])
def test_clips_that_show_which_vehicle_go_with_their_video(place, tmp_path, how):
    s, f, own, _ = place
    for name in ("IMG_1_100_1-2-3-4-19816006559853.mp4", "IMG_1_100_-92-801-191-930-37706129359130.mp4", "IMG_1_2_100_1-2-3-4-219816006559853.mp4"):
        (f.pictures / name).write_bytes(b"x")
    if how == "age":
        choose(s, 30, None)
        keep.delete(s, f, NOW)
        assert [p.name for p in f.pictures.glob("*.mp4")] == ["IMG_1_2_100_1-2-3-4-219816006559853.mp4"]  # of the younger video
    else:
        keep.forget_camera(s, f, tmp_path / "views", "Yard")
        assert not list(f.pictures.glob("*.mp4"))
