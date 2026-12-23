import sqlite3

import pytest

from scenelog.store import Store


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "scenelog.db")
    yield s
    s.close()


def visit(start, end=None, place="bay", **more):
    return {"place": place, "kind": "visit", "what": "vehicle", "start_s": start, "end_s": end,
            "arrival_seen": True, "leaving_seen": end is not None, **more}


def recording(store):
    return store.recording(store.camera("yard", {"places": []}), "2026-12-24", 36000.0, 39600.0, ["a.mov"])


def test_diary_survives_closing_and_opening(tmp_path):
    s = Store(tmp_path / "x.db")
    s.save_entries(recording(s), [visit(36100.0, 37000.0), visit(36050.0)])
    s.close()
    s = Store(tmp_path / "x.db")
    assert [e["start_s"] for e in s.diary("yard", "2026-12-24")] == [36050.0, 36100.0]
    s.close()


def test_a_correction_keeps_what_scenelog_wrote_and_can_be_undone(store):
    (i,) = store.save_entries(recording(store), [visit(36100.0, 37000.0)])
    store.correct(i, "end_s", 37020.0, "owner")
    store.correct(i, "end_s", 37030.0, "owner")
    e = store.diary()[0]
    assert (e["end_s"], e["original"], e["corrected_by"]) == (37030.0, {"end_s": 37000.0}, "owner")
    assert store.undo(i) and store.diary()[0]["end_s"] == 37020.0
    assert store.undo(i) and store.diary()[0]["original"] == {}
    assert not store.undo(i)


def test_running_again_keeps_corrections_and_clicks(store):
    r = recording(store)
    alert = {"rule": "long", "name": "Stayed long", "s": 36700.0}
    i, j = store.save_entries(r, [visit(36100.0, 37000.0, alerts=[alert]), visit(38000.0, 38100.0)])
    store.correct(i, "end_s", 37020.0, "owner")
    store.click(store.alerts()[0]["id"], False, "owner")
    store.save_entries(r, [visit(36102.0, 37001.0, alerts=[alert]), visit(38500.0, 38600.0)])
    d = store.diary()
    assert [(e["start_s"], e["end_s"]) for e in d] == [(36102.0, 37020.0), (38500.0, 38600.0)]
    assert [a["useful"] for a in store.alerts()] == [False]


def test_a_corrected_line_the_new_run_missed_stays(store):
    r = recording(store)
    (i,) = store.save_entries(r, [visit(36100.0, 37000.0)])
    store.correct(i, "start_s", 36090.0, "owner")
    store.save_entries(r, [visit(39000.0)])
    assert [e["start_s"] for e in store.diary()] == [36090.0, 39000.0]


def test_removed_and_hand_written_lines(store):
    r = recording(store)
    (i,) = store.save_entries(r, [visit(36100.0, 37000.0)])
    store.correct(i, "removed", True, "owner")
    store.add_by_hand(r, "owner", "bay", "visit", 38000.0, what="truck", end_s=38200.0)
    d = store.diary()
    assert [(e["what"], e["by_person"]) for e in d] == [("truck", True)]
    assert len(store.diary(with_removed=True)) == 2
    store.save_entries(r, [])
    assert [e["what"] for e in store.diary()] == ["truck"]


def test_time_window_finds_a_visit_that_spans_it(store):
    store.save_entries(recording(store), [visit(36100.0, 37000.0), visit(38000.0, 38100.0)])
    assert [e["start_s"] for e in store.diary(from_s=36500.0, to_s=36600.0)] == [36100.0]


def test_only_known_fields_and_lines_can_be_corrected(store):
    (i,) = store.save_entries(recording(store), [visit(36100.0)])
    with pytest.raises(ValueError):
        store.correct(i, "recording_id", 7, "owner")
    with pytest.raises(KeyError):
        store.correct(i + 99, "end_s", 1.0, "owner")


def test_a_file_from_another_version_is_refused(tmp_path):
    db = sqlite3.connect(tmp_path / "y.db")
    db.execute("PRAGMA user_version = 99")
    db.close()
    with pytest.raises(ValueError):
        Store(tmp_path / "y.db")
