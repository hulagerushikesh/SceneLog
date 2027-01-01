import datetime as dt

import pytest

from scenelog.search import find, fits, picked, span_of, understand
from scenelog.store import Store

TODAY = dt.date(2026, 12, 29)
WATCHED = (14 * 3600 + 50 * 60, 16 * 3600)  # 2:50 to 4 in the afternoon
PM3 = 15 * 3600


def asked(text, watched=WATCHED):
    q = understand(text, ["Main gate", "Red gate"], TODAY)
    s = span_of(q, watched)
    return q | s | {"time": (s["span"], s["around"] if s["span"] == "around" else s["from"], s["to"])}


@pytest.mark.parametrize("text, kinds, colours, did, time", [
    ("white van after 3", ["car", "truck"], ["white or silver"], None, ("after", PM3, None)),
    ("White cars after 3 p.m.", ["car"], ["white or silver"], None, ("after", PM3, None)),
    ("show me all the black trucks", ["truck"], ["dark"], None, ("", None, None)),
    ("red or blue cars before 3:30", ["car"], ["red", "blue"], None, ("before", None, PM3 + 1800)),
    ("cars and buses between 3 and 4", ["car", "bus"], [], None, ("between", PM3, PM3 + 3600)),
    ("car from 3 to 3:15", ["car"], [], None, ("between", PM3, PM3 + 900)),
    ("cars 3-4 pm", ["car"], [], None, ("between", PM3, PM3 + 3600)),
    ("did a bus come in at half past three?", ["bus"], [], "in", ("around", PM3 + 1800, None)),
    ("which cars left after 15:20", ["car"], [], "out", ("after", PM3 + 1200, None)),
    ("vehicles parked around 3 o'clock", ["vehicle"], [], "stopped", ("around", PM3, None)),
    ("silver car 3pm", ["car"], ["white or silver"], None, ("around", PM3, None)),
    ("whte vehicals aftr 3", ["vehicle"], ["white or silver"], None, ("after", PM3, None)),
    ("people in the afternoon", ["person"], [], None, ("between", 12 * 3600, 17 * 3600)),
    ("truck after noon", ["truck"], [], None, ("after", 12 * 3600, None)),
    ("cars after 3 and before 4", ["car"], [], None, ("between", PM3, PM3 + 3600)),
    ("cars that went in the afternoon", ["car"], [], None, ("between", 12 * 3600, 17 * 3600)),
    ("how many two wheelers left after three thirty", ["motorcycle"], [], "out", ("after", PM3 + 1800, None)),
    ("four-wheelers after 3 forty five", ["car", "truck"], [], None, ("after", PM3 + 2700, None)),
    ("cars entering before 4 o clock", ["car"], [], "in", ("before", None, PM3 + 3600)),
    ("bikes", ["motorcycle"], [], None, ("", None, None)),
    ("", [], [], None, ("", None, None)),
])
def test_what_a_search_means(text, kinds, colours, did, time):
    q = asked(text)
    assert (q["kinds"], q["colours"], q["did"], q["time"], q["unknown"]) == (kinds, colours, did, time, [])


@pytest.mark.parametrize("text, watched, start", [
    ("after 3", None, PM3), ("after 9", None, 9 * 3600), ("after 9", (20 * 3600, 23 * 3600), 21 * 3600), ("after 3", (3600, 5 * 3600), 3 * 3600),
    ("after 12", None, 12 * 3600), ("after 3 am", WATCHED, 3 * 3600), ("after 0:30", WATCHED, 1800)])
def test_a_bare_hour_is_the_one_there_is_video_of(text, watched, start):
    assert asked(text, watched)["from"] == start


@pytest.mark.parametrize("text, a, b", [("from 11 to 1", 11, 13), ("between 11 and 1 pm", 11, 13), ("from 3 to 4 pm", 15, 16), ("between 9 and 5", 9, 17)])
def test_two_times_run_forward(text, a, b):
    q = asked(text, None)
    assert (q["from"], q["to"]) == (a * 3600, b * 3600)


def test_what_is_not_known_is_said():
    q = understand("white cars in the last 10 minutes", [], TODAY)
    assert q["unknown"] == ["last", "10", "minutes"] and q["times"] == {} and "did not understand" in q["notes"][0]
    assert "cannot tell yellow" in understand("yellow car", [], TODAY)["notes"][0]
    assert "rickshaw" in understand("rickshaw after 3", [], TODAY)["notes"][0]
    assert "a car or a truck" in understand("van", [], TODAY)["notes"][0]
    assert understand("not a car", [], TODAY)["unknown"] == ["not"]
    assert understand("zzz <b>", [], TODAY)["unknown"] == ["zzz", "<b>"]


@pytest.mark.parametrize("text, least, most, did", [
    ("cars longer than 10 minutes", 600, None, None), ("cars parked for more than half an hour", 1800, None, "stopped"),
    ("cars that stopped for under a minute", None, 60, "stopped"), ("cars that stayed at least 30 seconds after 3", 30, None, "stopped"),
    ("cars there between 5 and 10 minutes", 300, 600, None), ("cars parked for 2 hours or more", 7200, None, "stopped"),
    ("cars that waited over ten mins", 600, None, "stopped"), ("cars after 3", None, None, None)])
def test_how_long(text, least, most, did):
    q = asked(text)
    assert (q["at_least"], q["at_most"], q["did"], q["unknown"]) == (least, most, did, [])
    assert (q["from"] == PM3) == ("after 3" in text)


@pytest.mark.parametrize("text, pick, count, start", [
    ("which car was parked longest", "longest", 1, None), ("the last 3 cars", "last", 3, None), ("first truck after 3", "first", 1, PM3),
    ("3 longest stops", "longest", 3, None), ("when did the last car leave", "last", 1, None), ("which one stayed the longest", "longest", 1, None),
    ("latest red car", "last", 1, None), ("cars", None, 1, None)])
def test_which_of_them(text, pick, count, start):
    q = asked(text)
    assert (q["pick"], q["count"], q["from"], q["unknown"]) == (pick, count, start, [])


def test_picking_the_longest_and_the_last():
    a, b = line(start=PM3, end=PM3 + 60.0), line(start=PM3 + 10, end=PM3 + 700.0)
    c = line(start=PM3 + 100, end=PM3 + 130.0)
    there = line(start=WATCHED[0], end=WATCHED[1], arrival_seen=False, leaving_seen=False)
    gone = line(kind="crossing", start=PM3 + 500, end=None, direction="out")
    get = lambda text, *es: picked([e for e in es if fit(text, e)], understand(text, [], TODAY))  # noqa: E731
    assert get("longest", a, b, c, gone) == [b] and get("shortest", a, b, c, there) == [c]
    assert get("longest", a, b, there, there) == [there, there]  # as long as each other
    assert get("last car", a, b, c, there) == [c] and get("last car that left", a, b, c, there) == [b]
    assert get("last car", a, b, c, gone) == [gone] and get("first car", there, a, b) == [a] and get("first car", there) == [there]
    assert get("last 2 cars", a, b, c) == [b, c] and get("longest red car", a) == []
    assert get("cars longer than 5 minutes", a, b, c, there, gone) == [b, there]
    assert get("cars under 5 minutes", a, b, c, there, line(arrival_seen=False, end=PM3 + 20.0)) == [a, c]  # how long is not known for the last


def test_how_long_a_stop_cut_off_by_the_end_of_the_video_lasted_is_not_known(tmp_path):
    s = Store(tmp_path / "x.db")
    a, b = WATCHED
    rec = s.recording(s.camera("Yard", {"places": []}), "2026-12-28", a, b, [{"name": n, "start_s": x, "end_s": y, "paused": []} for n, x, y in (("1", a, PM3), ("2", PM3 + 30, b))])
    stop = lambda x, y: line(kind="stay", start=x, end=y, arrival_seen=None, leaving_seen=None, place="bay")  # noqa: E731
    s.save_entries(rec, [stop(b - 900, b - 0.2), stop(PM3 - 200, PM3)])  # the second ends with a file, and the next file follows
    ask = lambda text: find(s, text, "Yard", "2026-12-28", TODAY)["n"]  # noqa: E731
    assert ask("cars longer than 10 minutes") == 1 and ask("cars longer than 20 minutes") == 0
    assert ask("cars under 20 minutes") == 1 and ask("cars under 5 minutes") == 1  # only the one that was seen to go
    assert ask("longest") == 1 and ask("2 shortest stops") == 1
    s.close()


def test_two_happenings_in_one_search_are_both_shown():
    q = understand("car came at 3 and left at 4", [], TODAY)
    assert q["did"] is None and "one at a time" in " ".join(q["notes"]) and q["unknown"] == ["4"]


def test_a_camera_named_in_the_search_is_not_a_colour():
    q = asked("cars at the red gate after 3")
    assert (q["camera"], q["colours"], q["from"], q["unknown"]) == ("Red gate", [], PM3, [])


@pytest.mark.parametrize("text, day", [
    ("cars today", {"date": TODAY}), ("cars yesterday after 3", {"date": TODAY - dt.timedelta(days=1)}),
    ("cars on 13 march", {"month": 3, "day": 13, "year": None}), ("march 13th 2018 cars", {"month": 3, "day": 13, "year": 2018}),
    ("cars on Tuesday", {"weekday": 1})])
def test_days(text, day):
    q = understand(text, [], TODAY)
    assert q["day"] == day and q["kinds"] == ["car"] and not q["unknown"]


def line(kind="visit", start=PM3, end=PM3 + 600.0, look="car", colour="white or silver", what="vehicle", **more):
    return {"kind": kind, "what": what, "start_s": start, "end_s": end, "direction": None, "arrival_seen": True, "leaving_seen": True,
            "detail": {"box": [0, 0, 9, 9], "look": {"kind": look, "colour": colour, "numbers": {"sure": 1.0}}}} | more


def fit(text, e):
    q = understand(text, [], TODAY)
    return fits(e, q, span_of(q, WATCHED))


def test_which_lines_fit():
    assert fit("white van after 3", line()) and fit("white van after 3", line(look="truck"))
    assert not fit("white van after 3", line(look="bus")) and not fit("red van", line())
    assert not fit("white van after 3", line(start=PM3 - 900, end=PM3 - 60)) and fit("white van after 3", line(start=PM3 - 900))
    assert not fit("cars", line(what="person")) and fit("vehicles", line(look=None)) and fit("people", line(what="person"))


def test_coming_and_going_count_at_their_own_time():
    e = line(start=PM3 - 600, end=PM3 + 600.0)
    assert not fit("cars that arrived after 3", e) and fit("cars that left after 3", e) and not fit("cars that left before 3", e)
    assert not fit("cars that left", line(leaving_seen=False)) and not fit("cars that left after 3", line(end=None, leaving_seen=False))
    out = line(kind="crossing", end=None, direction="out")
    assert fit("cars that left", out) and not fit("cars that came in", out) and not fit("parked cars", out)


def test_other_days_and_cameras_are_counted(tmp_path):
    s = Store(tmp_path / "x.db")
    for name, date, n in (("Yard", "2026-12-28", 1), ("Yard", "2026-12-24", 2), ("Main gate", "2026-12-28", 3)):
        rec = s.recording(s.camera(name, {"places": []}), date, WATCHED[0], WATCHED[1], [{"name": "a", "start_s": WATCHED[0], "end_s": WATCHED[1], "paused": []}])
        s.save_entries(rec, [line(start=PM3 + i, place="bay") for i in range(n)])
    ask = lambda text: find(s, text, "Yard", "2026-12-28", TODAY)  # noqa: E731
    r = ask("white van after 3")
    assert (r["camera"], r["date"], r["n"], r["from"]) == ("Yard", "2026-12-28", 1, PM3)
    assert r["others"] == [{"camera": "Main gate", "date": "2026-12-28", "n": 3}, {"camera": "Yard", "date": "2026-12-24", "n": 2}]
    r = ask("white car main gate")
    assert (r["camera"], r["n"], r["others"]) == ("Main gate", 3, [])
    assert ask("cars on 24 december")["date"] == "2026-12-24" and ask("cars yesterday")["others"] == [{"camera": "Main gate", "date": "2026-12-28", "n": 3}]
    r = ask("cars on 1 december")
    assert r["date"] == "2026-12-28" and r["notes"][0].startswith("There is no diary for 1 Dec")
    assert ask("red car")["others"] == []
    s.close()
