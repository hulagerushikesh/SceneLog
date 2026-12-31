"""Which alerts of a live camera become a notice on the Mac."""
import datetime as dt

import pytest

from scenelog.store import Store
from scenelog.tell import clock, news

DAY = "2026-12-30"
SCENE = {"places": [{"name": "bay", "type": "area", "polygon": [[0, 0], [9, 0], [9, 9]]}]}


class Camera:
    def __init__(self, store, name="Yard", begins=0.0):
        self.store, self.name, self.id = store, name, store.camera(name, SCENE)
        self.rec = store.recording(self.id, DAY, begins, 80000.0, [{"start_s": begins, "end_s": 80000.0}])

    def write(self, *rows, rec=None):
        """Each row: when it began, when its alert went off (None: it did not), and what is unusual about it."""
        return self.store.save_entries(rec or self.rec, [
            {"place": "bay", "kind": "visit", "what": "vehicle", "start_s": s, "end_s": more.get("end", (at or s) + 5), "arrival_seen": more.get("seen", True), "leaving_seen": False,
             "alerts": [{"rule": more.get("rule", "long"), "name": more.get("name", "Too long"), "s": at}] if at else []} for s, at, more in rows])

    def told(self, now_s, date=DAY):
        now = dt.datetime.fromisoformat(DAY) + dt.timedelta(seconds=now_s)
        return [n["s"] for n in news(self.store, self.id, self.name, date, now)]


@pytest.fixture
def yard(tmp_path):
    store = Store(tmp_path / "s.db")
    yield Camera(store)
    store.close()


def test_a_notice_says_what_where_and_when(yard):
    (line,) = yard.write((1000.0, 47500.0, {}))
    (n,) = news(yard.store, yard.id, "Yard", DAY, dt.datetime(2026, 12, 30, 13, 12))
    (a,) = yard.store.alerts("Yard", DAY)
    assert n == {"alert": a["id"], "camera": "Yard", "date": DAY, "s": 47500.0, "title": "Too long", "text": "Yard, 1:11 pm"}
    assert [clock(s) for s in (0, 3599, 43200, 86399)] == ["12:00 am", "12:59 am", "12:00 pm", "11:59 pm"]


def test_told_once_also_when_the_line_gets_another_number_and_time_or_the_app_restarts(yard):
    yard.write((1000.0, 2800.0, {}))
    assert yard.told(2810) == [2800.0] and yard.told(2830) == []
    yard.write((1003.0, 2803.0, {}))  # the same vehicle, worked out again
    assert yard.told(2850) == []


def test_alerts_close_together_are_one_notice_and_a_later_one_is_another(yard):
    yard.write((1000.0, 2800.0, {}), (1100.0, 2900.0, {}))
    assert yard.told(2910) == [2800.0]
    yard.write((1000.0, 2800.0, {}), (1100.0, 2900.0, {}), (1301.0, 3101.0, {}))
    assert yard.told(3110) == [3101.0]


def test_another_kind_or_another_camera_is_never_held_back(yard):
    yard.write((1000.0, 2800.0, {}), (1000.5, 2800.0, {"rule": "night", "name": "At night"}))
    other = Camera(yard.store, "Gate")
    other.write((1000.0, 2800.0, {}))
    assert yard.told(2810) == [2800.0, 2800.0] and other.told(2810) == [2800.0]


def test_vehicles_already_there_are_one_notice_and_do_not_hide_a_later_arrival(yard):
    yard.write((10.0, 1810.0, {"seen": False}), (20.0, 1820.0, {"seen": False}), (120.0, 1920.0, {}))
    notices = news(yard.store, yard.id, "Yard", DAY, dt.datetime(2026, 12, 30, 0, 32, 5))
    assert [n["text"] for n in notices] == ["Yard, 12:30 am. Already there when the video began", "Yard, 12:32 am"]


def test_hidden_kinds_removed_lines_and_old_news_stay_quiet(yard):
    yard.write((1000.0, 2800.0, {}))
    (a,) = yard.store.alerts("Yard", DAY)
    yard.store.mute("Yard", a["like"], a["alike"], True, "You")
    assert yard.told(2810) == []
    yard.store.mute("Yard", a["like"], a["alike"], False, "You")
    yard.store.correct(a["entry_id"], "removed", True, "You")
    assert yard.told(2810) == []
    yard.store.undo(a["entry_id"])
    assert yard.told(2800 + 601) == [] and yard.told(2800 + 599) == [2800.0]


def test_an_alert_just_before_midnight_is_told_after_it(yard):
    yard.write((80000.0, 86395.0, {}))
    assert yard.told(86400 + 4) == [86395.0]


def test_after_a_break_what_was_there_does_not_hide_a_later_arrival(yard):
    yard.store.recording(yard.id, DAY, 0.0, 9000.0, [{"start_s": 0.0, "end_s": 5000.0}, {"start_s": 6000.0, "end_s": 7000.0}, {"start_s": 7002.0, "end_s": 9000.0}])
    yard.write((6005.0, 7805.0, {"seen": False}), (6125.0, 7925.0, {}))
    (a, b) = news(yard.store, yard.id, "Yard", DAY, dt.datetime(2026, 12, 30, 2, 12, 10))
    assert a["text"].endswith("Already there when the video began") and b["s"] == 7925.0


def test_a_corrected_arrival_does_not_tell_the_same_alert_again(yard):
    yard.write((10.0, 1810.0, {"seen": False}))
    assert yard.told(1815) == [1810.0]
    yard.store.correct(yard.store.alerts("Yard", DAY)[0]["entry_id"], "start_s", 5.0, "You")
    assert yard.told(1900) == []


def test_a_time_still_to_come_is_no_news(yard):
    yard.write((60000.0, 62800.0, {}))
    assert yard.told(2000) == [] and yard.told(62800) == [62800.0]


@pytest.mark.parametrize("evening, says", [
    ([(82000.0, 83800.0)], []),  # told at 11:16 pm, still there
    ([(82000.0, 83800.0), (85800.0, None)], ["Yard, 12:30 am. Already there at midnight"]),  # one came at 11:50 pm
    ([], ["Yard, 12:30 am. Already there at midnight"]),  # nobody knows since when
])
def test_what_stood_there_at_midnight_is_told_only_when_it_was_not_before(yard, evening, says):
    night = yard.store.recording(yard.id, "2026-12-29", 0.0, 86399.5, [{"start_s": 0.0, "end_s": 86399.5}])
    yard.write(*((s, at, {"end": 86399.0}) for s, at in evening), rec=night)
    yard.write(*((1.0 + i, 1801.0 + i, {"seen": False}) for i in range(max(1, len(evening)))))
    assert [n["text"] for n in news(yard.store, yard.id, "Yard", DAY, dt.datetime(2026, 12, 30, 0, 30, 5))] == says


def test_when_the_camera_was_off_at_midnight_the_notice_is_as_on_any_morning(yard):
    yard.write((1.0, 1801.0, {"seen": False}))
    (n,) = news(yard.store, yard.id, "Yard", DAY, dt.datetime(2026, 12, 30, 0, 30, 5))
    assert n["text"].endswith("when the video began")
