"""Correcting a time by pointing at the moment in the clip: where a clip begins, as the app says it, and what the
page makes of it, run in Node with a pretend video."""
import http.client
import json
import shutil
import subprocess
import threading

import pytest

from scenelog.app import PAGE, clip_moment, clip_start, make_server
from scenelog.store import Store

DATE = "2026-12-24"
LINES = [("gate", "crossing", 36100.25, None), ("gate", "crossing", 36001.5, None), ("bay", "visit", 36200.0, 36300.5)]


def write(store, lines=LINES):
    """The diary of a camera; the same call again writes it anew, as a live camera does."""
    rec = store.recording(store.camera("Yard", {"places": []}), DATE, 36000.0, 39600.0,
                          [{"name": "a", "start_s": 36000.0, "end_s": 39600.0, "video": str(store.path.parent / "yard.avi"), "dets": "x"}])
    return store.save_entries(rec, [{"place": place, "kind": kind, "what": "vehicle", "start_s": a, "end_s": b, "arrival_seen": True, "leaving_seen": True,
                                     "direction": "in" if kind == "crossing" else None, "detail": {"box": [1, 2, 3, 4], "end_box": [5, 6, 7, 8]}}
                                    for place, kind, a, b in lines])


@pytest.fixture
def app(tmp_path, monkeypatch):
    def make(self, m, kind):  # no video is read: only where the clip begins is asked here
        (tmp_path / "clip.mp4").write_bytes(b"0123456789")
        m["as_asked"] = m["as_asked"] and not ask.gone
        m |= {"older": True} if ask.older else {}
        return tmp_path / "clip.mp4"

    monkeypatch.setattr("scenelog.app.Pictures._make", make)
    path = tmp_path / "scenelog.db"
    store = Store(path)
    write(store)
    server = make_server(path, 0, login=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def ask(method, url, body=None):
        c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        c.request(method, url, json.dumps(body) if body is not None else None, {"Cookie": f"scenelog_{server.server_port}={server.page.split('key=')[1]}", "X-SceneLog": "1"})
        r = c.getresponse()
        r.read()
        return r

    ask.gone, ask.older, ask.store = False, False, store
    yield ask
    server.shutdown()
    server.server_close()
    store.close()


def starts(app, clip, method="HEAD"):
    r = app(method, f"/media/{clip}")
    assert r.status == 200
    return r.headers["X-Starts"]


def test_the_app_says_at_which_second_a_clip_begins(app):
    assert starts(app, "1/start.mp4") == starts(app, "1/start.mp4", "GET") == "36096.25"  # four seconds before the event
    assert starts(app, "2/start.mp4") == "36000.00"  # so early in the video that the clip begins with it
    assert (starts(app, "3/start.mp4"), starts(app, "3/end.mp4")) == ("36196.00", "36296.50")


def test_a_correction_does_not_move_the_clip(app):
    assert app("POST", "/api/fix", {"entry": 3, "changes": {"start_s": 36190, "end_s": 36400}}).status == 200
    assert (starts(app, "3/start.mp4"), starts(app, "3/end.mp4")) == ("36196.00", "36296.50")


def test_an_older_clip_kept_without_its_video_has_no_known_start(app):
    app.gone = True
    r = app("HEAD", "/media/1/start.mp4")
    assert r.status == 200 and r.headers["X-Marks"] == "other" and "X-Starts" not in r.headers


def test_a_clip_cut_by_an_older_rule_has_no_known_start_but_its_corners_are_right(app):
    app.older = True
    r = app("HEAD", "/media/1/start.mp4")
    assert r.status == 200 and r.headers["X-Marks"] == "as asked" and "X-Starts" not in r.headers


def test_the_clip_on_the_screen_keeps_its_start_when_a_live_diary_goes_on(app):
    clip = "3/end.mp4?opening="
    assert starts(app, clip + "a") == "36296.50"
    write(app.store, [*LINES[:2], ("bay", "visit", 36200.0, 36360.5)])  # it is still there, a minute later
    assert (starts(app, clip + "a"), starts(app, clip + "b")) == ("36296.50", "36356.50")


def test_a_clip_begins_where_it_is_cut(tmp_path):
    """The sum beside ``write_clip``: on a real video of 20 seconds, each with its own grey, the first picture is the one meant."""
    import cv2
    import numpy as np

    from scenelog.media import AFTER_S, BEFORE_S, write_clip
    video = cv2.VideoWriter(str(tmp_path / "grey.avi"), cv2.VideoWriter_fourcc(*"MJPG"), 10, (320, 180))
    for i in range(200):
        video.write(np.full((180, 320, 3), 20 + i // 10 * 10, np.uint8))
    video.release()
    for t in (1.5, 9.0, 18.0):
        cap = cv2.VideoCapture(str(tmp_path / "grey.avi"))
        write_clip(cap, 10.0, t - BEFORE_S, t + AFTER_S, [], [], tmp_path / "clip.mp4")
        cap.release()
        clip = cv2.VideoCapture(str(tmp_path / "clip.mp4"))
        begins = clip_start({"s": 50000.0 + t, "t": t}) - 50000.0
        for later in (0, 1, 1.9):
            clip.set(cv2.CAP_PROP_POS_MSEC, later * 1000 + 20)
            assert abs(clip.read()[1].mean() - (20 + int(begins + later) * 10)) < 4, (t, later)


# ---- the page ----
STAND_INS = r"""
const node = () => ({ hidden:false, style:{}, attrs:{}, kids:[], heard:{}, textContent:"", value:"", setAttribute(k, v) { this.attrs[k] = v; }, getAttribute(k) { return this.attrs[k] ?? null; },
  addEventListener(n, f) { (this.heard[n] ??= []).push(f); }, fire(n) { for (const f of this.heard[n] || []) f(); }, replaceChildren() {}, showModal() { this.open = true; }, close() { this.open = false; },
  querySelector() { return this.box ??= node(); }, get firstChild() { return this.word ??= node(); } });
const page = {}, $ = id => page[id] ??= node(), document = { querySelectorAll:() => [] }, window = { scrollY:0, scrollTo() {} }, v = $("vid");
Object.assign(v, { currentTime:0, paused:true, play() { v.paused = false; return Promise.resolve(); }, pause() { v.paused = true; } }); Object.defineProperty(v, "src", { set(x) { v.attrs.src = x; v.currentTime = 0; v.paused = true; } });
const clipOf = (e, end) => `${e.id}-${end ? "end" : "start"}`, title = () => "Car", judging = () => {}, named = () => "", by = () => "you", was = () => "", fresh = () => false, load = async () => {}, order = [];
const sent = [], ask = async (url, body) => { sent.push(body.changes ?? body); }, soon = () => new Promise(f => setTimeout(f, 0)); let film = null, current = null, moment = 0, answers = {}, data = { covered:[[36000, 39600]] };
const fetch = async url => { const s = answers[url.split("&")[0]]; return { headers:{ get:k => k === "X-Starts" ? s ?? null : "as asked" } }; };
const line = (id, kind, start_s, end_s = null, more = {}) => ({ id, kind, start_s, end_s, picture:true, direction:kind === "crossing" ? "in" : null, arrival_seen:1, leaving_seen:1, removed:false, original:{}, ...more });
const open = async (e, end, t = 0) => { play(e, end); await soon(); v.fire("loadeddata"); go(t); }, go = t => { v.currentTime = t; v.fire("seeking"); v.fire("timeupdate"); };
const shown = () => !$("fix").hidden && !$("fx-point").hidden, says = () => $("fx-now").textContent, boxes = () => [fx("fx-start").value, fx("fx-end").value], save = () => { $("fix").onsubmit({ preventDefault() {} }); return $("fx-trouble").textContent; };
"""


def page(steps):
    text = PAGE.read_text()

    def part(a, b):
        return text[text.index(a):text.index(b, text.index(a))]

    code = part("const secs =", "const hourOf") + part("const lastSeen", "\n") + "\n" + part("function play(", "// ---- watch the day") + part("// ---- fixing a line", "// ---- saving the clip")
    if shutil.which("node") is None:
        pytest.skip("needs Node to run the page's script")
    r = subprocess.run(["node", "-e", f"{STAND_INS}{code}\n(async () => {{ const out = []; {steps}\nconsole.log(JSON.stringify(out)); }})();"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


GATE = """answers = { "1-start":"36096.96" }; const e = line(1, "crossing", 36100.96); await open(e, false, 2);"""
VISIT = """answers = { "3-start":"36196.00", "3-end":"36296.50" }; const e = line(3, "visit", 36200, 36300.5); await open(e, false);"""


def test_a_gate_line_is_pointed_at_with_one_button_and_only_its_time_changes():
    before, paused, now, button, other, moved, box, word, sent = page(GATE + """out.push(shown()); $("mend").onclick(); out.push(v.paused, says(), $("fx-came").textContent, $("fx-went").hidden);
        v.play(); go(7.5); out.push(says()); $("fx-came").onclick(); out.push([v.paused, fx("fx-start").value], $("fx-set").textContent); save(); out.push(sent);""")
    assert (before, paused, button, other) == (False, True, "It crossed at this moment", True)
    assert (now, moved) == ("The clip is at 10:01:38 am", "The clip is at 10:01:44 am")
    assert box == [True, "10:01:44"] and word == "Time is set to 10:01:44 am. Press Save to keep it."
    assert sent == [{"start_s": 36104}]


def test_scenelogs_own_moment_is_its_own_second_and_no_change():
    """Also when the player says a hair less, and when the event was at the very end of a second."""
    assert page(GATE + """$("mend").onclick(); for (const t of [3.9999, 4]) { go(t); $("fx-came").onclick(); out.push(fx("fx-start").value, save()); }
        answers = { "2-start":"36096.00" }; await open(line(2, "crossing", 36100), false, 3.9999); $("fx-came").onclick(); out.push(fx("fx-start").value, sent);"""
                ) == ["10:01:40", "Nothing was changed."] * 2 + ["10:01:40", []]


def test_a_visit_has_both_buttons_and_both_times_are_saved_together():
    buttons, first, gap, words, last, sent = page(VISIT + """$("mend").onclick(); out.push([$("fx-came").textContent, $("fx-went").textContent, $("fx-went").hidden]); go(1); $("fx-came").onclick(); out.push($("fx-set").textContent);
        play(e, true); out.push(shown()); await soon(); v.fire("loadeddata"); go(6); out.push(says()); $("fx-went").onclick(); out.push([...boxes(), $("fx-set").textContent]); save(); out.push(sent);""")
    assert buttons[0] == "It arrived at this moment" and buttons[2] is False  # the other one has its word in the page itself
    assert first == "Arrived is set to 10:03:17 am. Press Save to keep it." and gap is False  # the next clip is not there yet
    assert words == "The clip is at 10:05:02 am" and last == ["10:03:17", "10:05:02", "Left is set to 10:05:02 am. Press Save to keep it."]
    assert sent == [{"start_s": 36197, "end_s": 36302}]


def test_after_a_correction_the_clip_still_shows_its_own_time():
    assert page("""answers = { "3-start":"36196.00" }; await open(line(3, "visit", 36190, 36300, { corrected_by:"You", original:{ start_s:36200 } }), false, 4); $("mend").onclick(); out.push(says(), boxes()[0]);"""
                ) == ["The clip is at 10:03:20 am", "10:03:10"]


def test_without_a_known_start_there_is_nothing_to_point_at_and_typing_works():
    old, waiting, gone, film, typed, sent = page("""const e = line(1, "crossing", 36100); await open(e, false); $("mend").onclick(); out.push(shown());
        answers = { "1-start":"36096.00" }; play(e, false); await soon(); out.push(shown()); v.fire("loadeddata"); if (!shown()) out.push("never shown"); v.fire("error"); out.push(shown());
        film = {}; v.fire("loadeddata"); out.push(shown()); film = null; fx("fx-start").value = "10:01:45"; save(); out.push("10:01:45", sent);""")
    assert (old, waiting, gone, film) == (False, False, False, False) and sent == [{"start_s": 36105}]


def test_a_late_answer_about_the_clip_before_says_nothing_about_this_line():
    by_hand, adding = page("""answers = { "1-start":"36096.00" }; play(line(1, "crossing", 36100), false); play(line(9, "visit", 36150, null, { picture:false }), false); v.fire("loadeddata"); await soon(); $("mend").onclick(); out.push(shown());
        data.places = [{ name:"", type:"area" }]; globalThis.Option = class {}; addLine(); out.push(shown());""")
    assert (by_hand, adding) == (False, False)


NIGHT = 'data = { covered:[[72000, 108000]] }; '  # a video from 8 pm to 6 am


def test_after_midnight_the_boxes_show_a_time_of_day_and_keep_the_day():
    box, unchanged, sent = page(NIGHT + """answers = { "1-start":"90601.00" }; await open(line(1, "crossing", 90605), false, 4); $("mend").onclick(); out.push(fx("fx-start").value); out.push(save());
        go(6); $("fx-came").onclick(); save(); fx("fx-start").value = "23:59:50"; save(); out.push(sent);""")
    assert box == "01:10:05" and unchanged == "Nothing was changed."
    assert sent == [{"start_s": 90607}, {"start_s": 86390}]


def test_a_visit_over_midnight_is_corrected_on_the_right_day():
    boxes, sent = page(NIGHT + """answers = { "3-end":"87996.00" }; await open(line(3, "visit", 85800, 88000), true, 5); $("mend").onclick(); out.push(boxes());
        $("fx-went").onclick(); save(); fx("fx-start").value = "00:05:00"; fx("fx-end").value = "00:26:40"; save(); await open(line(4, "visit", 72600), false); mend(true); fx("fx-end").value = "05:00:00"; save(); out.push(sent);""")
    assert boxes == ["23:50:00", "00:26:40"]
    assert sent == [{"end_s": 88001}, {"start_s": 86700}, {"end_s": 104400}]


def test_a_video_that_ends_at_midnight_runs_past_it_by_as_much_as_a_clip_does():
    """A clip can be a little longer than the video: pointing at its end must not write a time 24 hours earlier."""
    assert page("""data = { covered:[[82800, 86400]] }; answers = { "1-start":"86391.00", "3-start":"86391.00", "3-end":"86392.00" };
        await open(line(1, "crossing", 86395), false, 9.2); $("mend").onclick(); $("fx-came").onclick(); out.push(fx("fx-start").value); save();
        await open(line(3, "visit", 86395, 86396), false, 9.2); mend(true); $("fx-came").onclick(); save(); await open(line(3, "visit", 86300, 86396), true, 9.5); mend(true); $("fx-went").onclick(); save();
        data = { covered:[[0, 86400]] }; await open(line(1, "crossing", 50000), false); mend(true); fx("fx-start").value = "00:01:40"; save(); out.push(sent);"""
                ) == ["00:00:00", [{"start_s": 86400}, {"start_s": 86400}, {"end_s": 86401}, {"start_s": 100}]]  # the last: a whole day of video, and no video of the night after


def test_an_end_before_the_start_is_a_slip_when_there_is_no_video_of_the_next_day():
    assert page("""await open(line(3, "visit", 36200, 36300), false); $("mend").onclick(); fx("fx-end").value = "09:50:00"; save(); fx("fx-start").value = "22:03:20"; fx("fx-end").value = "10:05:00"; save(); out.push(sent);"""
                ) == [[{"end_s": 35400}, {"start_s": 79400}]]  # and the app answers that the end is before the start


def test_typing_over_a_time_takes_the_word_about_it_away():
    assert page(GATE + """$("mend").onclick(); $("fx-came").onclick(); const was = $("fx-set").textContent; fx("fx-start").fire("input"); out.push(!!was, $("fx-set").textContent);""") == [True, ""]


def test_the_arrow_keys_do_not_leave_a_form_that_is_open():
    """They go to another event, and times not saved yet would be lost."""
    text = PAGE.read_text()
    start = text.index('document.addEventListener("keydown", ev => {  // on the whole page')
    keys = text[start:text.index("\n});", start) + 4]
    assert page("""let gone = 0, press; document.addEventListener = (n, f) => { press = key => f({ key, target:{ closest:() => null }, preventDefault() {} }); }; $("before").click = $("after").click = () => gone++; $("pause").hidden = true;
        """ + keys + """$("dlg").open = true; $("steps").hidden = false; $("fix").hidden = false; press("ArrowLeft"); press("ArrowRight"); out.push(gone); $("fix").hidden = true; press("ArrowLeft"); press("ArrowRight"); out.push(gone);""") == [0, 2]


def test_the_buttons_beside_the_clip_rest_while_the_form_is_open():
    assert page("""const a = line(1, "crossing", 36100), b = line(2, "crossing", 36200), now = () => out.push([$("before").disabled, $("after").disabled]); globalThis.onlyLeft = () => false; order.push(a, b);
        await open(a, false); now(); $("mend").onclick(); now(); play(a, false); now(); $("mend").onclick(); now(); $("after").onclick(); now();""") == [[True, False], [True, True], [True, True], [True, False], [False, True]]


def test_the_moment_of_the_clip_is_scenelogs_own(tmp_path):
    store = Store(tmp_path / "a.db")
    write(store)
    store.correct(1, "start_s", 36110, "You")
    assert clip_start(clip_moment(store, 1, False)) == 36096.25
    store.close()
