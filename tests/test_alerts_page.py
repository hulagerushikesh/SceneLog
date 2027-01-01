"""How the page shows joined alerts, and its words for what was and was not seen, run in Node without a browser."""
import json
import re
import shutil
import subprocess

import pytest

from scenelog.app import PAGE

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run the page's script")

STAND_INS = r"""
const node = text => ({ attrs:{}, kids:[], get children() { return this.kids; }, textContent:text ?? "", classList:{ add() {} }, setAttribute(k, v) { this.attrs[k] = v; }, addEventListener() {},
  append(...x) { this.kids.push(...x); }, replaceChildren(...x) { this.kids = x; },
  text() { return [this.textContent, ...this.kids.map(k => k.text ? k.text() : k)].filter(Boolean).join(" ").replace(/ +/g, " "); } });
const page = {}, $ = id => page[id] ??= node(), el = (t, c, text) => node(text), button = (w, f) => Object.assign(node(w), { onclick:f });
let data, current = null, judged = new Map(), again = () => {}, film = null, tab = "alerts", lastSeen = () => 9000, order = [];
const saved = []; let broken = false; const ask = async (url, body) => { if (broken) throw new Error("SceneLog has stopped."); saved.push(body); };
const photo = () => node(), COLOUR = c => !!c, me = { manager:true }, daily = () => {}, says = [], say = (...x) => says.push(x);
const car = (id, s, more = {}) => ({ id, kind:"crossing", direction:"in", sort:"car", colour:null, start_s:s, alerts:[], ...more });
const bay = (id, s, more = {}) => car(id, s, { kind:"visit", direction:null, end_s:s + 3000, arrival_seen:0, leaving_seen:0, ...more });
const day = (entries, joined) => joinUp({ live:false, covered:[[0, 1e6]], entries, joined, alerts:joined.flatMap(j => j.alerts.map(id => ({ id, name:j.name || "Late", entry_id:id, useful:null, s:entries.find(e => e.id === id).rang ?? entries.find(e => e.id === id).start_s }))) });
const group = (alerts, more = {}) => ({ id:alerts[0], hidden:false, from_start:false, alerts, ...more });
const cards = () => { alerts(); return $("list").kids.map(k => k.text()); };
"""


def run(steps):
    page = PAGE.read_text()

    def part(a, b):
        return page[page.index(a):page.index(b, page.index(a))]

    code = "\n".join([part("const clock =", "const hourOf"), part("const long =", "const icon"), part("const sortOf", "const nice"),
                      part("function details", "const named"), part("const was =", "let showGone"), part("const byHand", "const watchIt"),
                      "const watchIt = () => {};", part("function chip(", "// ---- the day in a sentence"), part("const one = (list", "const COLOUR"), part("function sums(", "function ways("),
                      part("const upper", "const paints"), part("const spread =", "function picks"), part("function picks", "// ---- the day strip"),
                      part("const shownAt", "\n"), part("let showHidden", "// ---- the day on one page"), part("function judging", "function play(")])
    r = subprocess.run(["node", "-e", f"{STAND_INS}{code}\n(async () => {{ const out = []; {steps}\nconsole.log(JSON.stringify(out)); }})();"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_a_row_for_each_joined_alert_and_one_for_all_the_single_ones():
    (card,), said, tile = run("""data = day([car(1, 57100), car(2, 57200), car(3, 60000), car(4, 61000), car(5, 62000), car(6, 62010)], [group([1, 2]), group([3]), group([4]), group([5, 6])]);
        out.push(cards(), says[0][0], picks(data.entries).text());""")
    assert said == "4 alerts, of 1 kind." and tile.endswith("4 alerts, 3:51 to 5:13 pm")
    assert re.findall(r"4 alerts|Went off 2 times, [\d:]+ to [\d:]+ pm|Went off 2 times, [\d:]+ pm|2 other alerts, once each", card) == [
        "4 alerts", "Went off 2 times, 3:51 to 3:53 pm", "Went off 2 times, 5:13 pm", "2 other alerts, once each"]
    assert card.count("Car, in") == 6  # every picture is there without pressing


def test_a_kind_that_never_repeats_needs_no_rows():
    (card,), one = run("""data = day([car(1, 57100), car(2, 60000)], [group([1]), group([2])]); out.push(cards(), rowsOf(data.joined).map(r => r.words));""")
    assert card.startswith("Late 2 alerts, went off 3:51 to 4:40 pm") and one == [""]


def test_vehicles_already_there_have_a_row_that_says_so():
    (card,) = run("""data = day([bay(1, 57000), bay(2, 57010, { sort:"truck" }), bay(3, 57800)], [group([1, 2], { from_start:true }), group([3])]); out.push(cards()[0]);""")
    assert "2 vehicles, already there when the video began" in card and "Went off once, 4:03 pm" in card


def test_the_time_of_an_alert_is_when_it_went_off_not_when_the_vehicle_left():
    card, tile = run("""data = day([bay(1, 57000, { leaving_seen:1, end_s:69000, rang:58800 }), bay(2, 57100, { rang:58900 })], [group([1, 2])]); out.push(cards()[0], picks(data.entries).text());""")
    assert "Went off 2 times, 4:20 to 4:21 pm" in card and "1 alert, 4:20 to 4:21 pm" in tile


def test_an_answer_beside_a_clip_is_for_the_whole_joined_alert():
    label, answers, sent, later = run("""data = day([car(1, 10), car(2, 20), car(3, 30)], [group([1, 2]), group([3])]); alerts();
        current = data.entries[1]; judged = new Map([[2, data.joined[0]]]); judging(); const [no] = $("judge").kids[0].kids.slice(-1);
        out.push($("judge").text()); await no.onclick(); out.push(data.alerts.map(a => a.useful), saved);
        data.joined[0].alerts.push({ useful:null }); out.push(answerTo(data.joined[0]));""")
    assert label == "Late, 2 times Useful Not useful"
    assert answers == [False, False, None] and sent == [{"alerts": [1, 2], "useful": False}]
    assert later is None  # one that joins later has no answer yet, so the whole has none


def test_when_an_answer_cannot_be_saved_everything_goes_back():
    answers, pressed, error = run("""data = day([car(1, 10), car(2, 20)], [group([1, 2])]); data.alerts[0].useful = true; alerts(); broken = true;
        const acts = $("list").kids[0].kids[0].kids[1]; await acts.kids[1].onclick();
        out.push(data.alerts.map(a => a.useful), acts.kids.map(b => b.attrs["aria-pressed"]), says.at(-1));""")
    assert answers == [True, None] and pressed == ["false", "false"] and error == ["SceneLog has stopped.", True]


def test_two_moments_of_one_joined_alert_in_one_clip_are_answered_once():
    names = run("""data = day([car(1, 10), car(2, 12), car(3, 14)], [group([1, 2]), group([3])]); const [a, b, c] = data.alerts;
        film = { at:0, clips:[{ moments:[{ e:a.e, alerts:[a] }, { e:b.e, alerts:[b] }, { e:c.e, alerts:[c] }] }] }; judging(); out.push(...$("judge").kids.map(k => k.text()));""")
    assert names == ["Late, 2 times, 12:00:10 am Useful Not useful", "Late, 12:00:14 am Useful Not useful"]


STAYS = """const told = (e, s = 58982) => chip({ place:"bay", arrival_seen:1, leaving_seen:1, ...e }, [], { s, e }).text().replaceAll("\u00a0", " "), at3 = 57180, seen = { arrival_seen:1, leaving_seen:1, end_s:58980 }, video = last => { data = { live:false, covered:[[57000, last]] }; lastSeen = () => last; }; video(61200); """


def test_the_picture_of_an_alert_says_when_it_went_off_and_how_long_it_was_there():
    whole, stop, minute, never, left, gone, unsure, open_end = run(STAYS + """out.push(told(bay(1, at3, seen)), told(bay(1, at3, { ...seen, kind:"stay", arrival_seen:null, leaving_seen:null })), told(bay(1, 58980, { ...seen, end_s:58990 })),
        told(bay(1, 57002, { from_start:true, end_s:59702 })), told(bay(1, 57002, { from_start:true, leaving_seen:1, end_s:58980 })), told(bay(1, at3, { arrival_seen:1, end_s:58980 })), told(bay(1, at3, { end_s:58980 })), told(bay(1, at3, { arrival_seen:1, end_s:null })));""")
    assert whole == stop == "Went off 4:23 pm There 3:53 to 4:23 pm" and minute == "Went off 4:23 pm There at 4:23 pm"
    assert never == "Went off 4:23 pm There since before the video began, at least 45 min"
    assert left == "Went off 4:23 pm There since before the video began, left 4:23 pm"
    assert gone == "Went off 4:23 pm There since 3:53 pm, last seen 4:23 pm" and unsure == "Went off 4:23 pm There at least 3:53 to 4:23 pm"
    assert open_end == "Went off 4:23 pm There since 3:53 pm"


def test_what_is_still_there_is_said_to_be():
    came, unsure, before, live, live_before, plaza, gone = run(STAYS + """video(59700); const last = { end_s:59695 }; out.push(told(bay(1, at3, { arrival_seen:1, ...last })), told(bay(1, at3, last)), told(bay(1, 57002, { from_start:true, ...last })));
        data.live = true; out.push(told(bay(1, at3, { arrival_seen:1, ...last })), told(bay(1, 57002, { from_start:true, ...last })),
            told(bay(1, at3, { kind:"stay", ...last })), told(bay(1, at3, { ...seen, ...last })));""")
    assert came == "Went off 4:23 pm There since 3:53 pm, still there when the video ended"
    assert unsure == "Went off 4:23 pm First seen 3:53 pm, still there when the video ended"
    assert before == "Went off 4:23 pm There since before the video began, at least 45 min"
    assert live == "Went off 4:23 pm There since 3:53 pm, still there" and live_before == "Went off 4:23 pm There since before the video began, still there"
    assert plaza == live and gone == "Went off 4:23 pm There 3:53 to 4:34 pm"  # seen leaving a moment ago


def test_a_corrected_stay_says_so_and_the_alert_keeps_its_own_time():
    shown, name = run(STAYS + """const e = bay(1, 57600, { ...seen, end_s:58200, original:{ start_s:57180, end_s:58980 }, corrected_by:"You", by:"You" }); out.push(told(e), chip(e, [], { s:58982, e }).kids[0].attrs["aria-label"]);""")
    assert shown.startswith("Went off 4:23 pm") and shown.endswith("There 4:00 to 4:10 pm, corrected by you")
    assert "Went off 4:23 pm · There 4:00 to 4:10 pm" in name and name.lower().count("corrected by you") == 1


def test_every_alert_picture_has_its_own_time_and_a_crossing_or_the_diary_only_one():
    (card,), (gate,), diary = run("""lastSeen = () => 61200; const two = [bay(1, 57000, { arrival_seen:1, rang:58800 }), bay(2, 57100, { arrival_seen:1, rang:59000 })]; data = day(two, [group([1, 2])]); out.push(cards());
        data = day([car(3, 57100)], [group([3])]); out.push(cards()); out.push(chip(two[0], []).text());""")
    assert "Went off 4:20 pm There since 3:50\u00a0pm, last seen 4:40\u00a0pm" in card  # a time is never split over two lines
    assert "Went off 4:23 pm There since 3:51\u00a0pm, last seen 4:41\u00a0pm" in card
    assert gate.endswith("3:51 pm Car, in") and diary == "3:50 pm"


def test_a_stop_cut_off_by_the_end_of_the_video_is_not_said_to_be_over():
    cut, row, over, before, both, live = run(STAYS + """video(57600); const e = bay(1, 57480, { kind:"stay", arrival_seen:null, leaving_seen:null, end_s:57599.8, cut_end:true }), say = e => [title(e), details(e, false, true)];
        out.push(told(e, 57540), say(e), say({ ...e, end_s:57590, cut_end:false }), say({ ...e, cut_start:true, cut_end:false }), told({ ...e, cut_start:true }, 57540)); data.live = true; out.push(say(e));""")
    assert cut == "Went off 3:59 pm There since 3:58 pm, still there when the video ended"
    assert row == ["Car stopped for at least 2 min", "Still there when the video ended"]
    assert over == ["Car stopped for 2 min", "Until 3:59 pm"] and live == ["Car stopped for at least 2 min", "Until 3:59 pm so far"]
    assert before == ["Car stopped for at least 2 min", "Already there when the video began · until 3:59 pm"]
    assert both == "Went off 3:59 pm There since before the video began, at least 2 min"


def test_the_longest_stay_is_never_told_shorter_than_one_seen_in_part():
    """The day's sentence, the tile and the report: as the search says it."""
    stop, visit, seen, picked = run("""const day = list => sums(list, false), whole = bay(1, 57000, { arrival_seen:1, leaving_seen:1, end_s:57600 }), cut = bay(2, 57000, { kind:"stay", end_s:58200, cut_end:true }), half = bay(3, 57000, { arrival_seen:1, end_s:58200 });
        out.push(day([whole, cut]), day([whole, half]), day([whole, { ...cut, cut_end:false }, bay(4, 57000)]), lastedFor(longest([whole, cut])));""")
    assert stop.endswith("The longest stay was at least 20 min.") and visit.endswith("The longest stay was at least 20 min.")
    assert seen.endswith("The longest stay was 20 min.") and picked == "at least 20 min"


def test_the_report_says_at_least_for_a_stop_that_was_cut_off():
    page = PAGE.read_text()
    start = page.index("  if (areas.length) box.append(el(\"h3\", \"\", \"Areas\")")
    part = page[start:page.index("  if (still) box.append", start)]
    areas, longest = run("""const tables = [], table = (head, rows) => { tables.push(rows); return node(); }, box = node(), areas = [{ name:"Plaza" }], clear = { arrival_seen:null, leaving_seen:null };
        const rows = [bay(1, 57000, { ...clear, kind:"stay", end_s:57120 }), bay(2, 57000, { ...clear, kind:"stay", end_s:57600, cut_end:true }), bay(3, 57000, { ...clear, kind:"stay", end_s:57300, cut_start:true })], of = () => rows; rows.forEach(e => e.place = "Plaza");
        """ + part + """ out.push(...tables);""")
    assert areas == [["Plaza", 2, 2, 2, "2 min", "at least 10 min"]]
    assert longest[0] == ["Plaza", "3:50:00 pm", "after 4:00:00 pm", "at least 10 min"] and longest[1][1:] == ["before 3:50:00 pm", "3:55:00 pm", "at least 5 min"] and longest[2][3] == "2 min"


def test_the_clip_window_says_when_the_alert_of_a_stay_went_off():
    one, name, joined, crossing = run("""data = day([bay(1, 57180, { rang:58982 }), bay(2, 57002, { rang:58802 }), bay(3, 57002, { rang:58810 }), car(4, 57100)], [group([1]), group([2, 3], { from_start:true }), group([4])]);
        judged = new Map([[1, data.joined[0]], [3, data.joined[1]], [4, data.joined[2]]]); const open = i => { current = data.entries[i]; judging(); return $("judge").text(); };
        out.push(open(0), $("judge").kids[0].attrs["aria-label"], open(2), open(3));""")
    assert one == "Went off 4:23 pm Useful Not useful" and name == "Was this alert useful? Late, went off 4:23 pm"
    assert joined == "Late, all 2 cars, this one went off 4:20 pm Useful Not useful" and crossing == "Useful Not useful"


def test_the_words_for_what_was_and_was_not_seen():
    chips, words = run("""out.push([car(1, 57100, { colour:"red" }), car(2, 57100), car(3, 57100, { sort:null, direction:"out" })].map(e => chip(e).text()));
        data = { live:false, covered:[[0, 9000]] }; const say = e => [title(e), details(e)]; const was = bay(1, 5, { from_start:true });
        out.push([say(was), say(bay(1, 700)), say({ ...was, end_s:8999 })]); data.live = true; out[1].push(say({ ...was, end_s:8999 }));""")
    assert chips == ["3:51 pm Red car, in", "3:51 pm Car, in", "3:51 pm Vehicle, out"]
    assert words == [["Car was there", "Already there when the video began · not seen leaving, last seen 12:50 am"],
                     ["Car was there", "Not seen arriving, first seen 12:11 am · not seen leaving, last seen 1:01 am"],
                     ["Car was there", "Already there when the video began · still there when the video ended"],
                     ["Car was there", "Already there when the video began · still there"]]


def test_the_old_words_are_gone_from_the_page():
    shown = re.sub(r"//.*", "", PAGE.read_text())
    assert not re.search(r"all along|[Aa]lready here|still here|was here|never moved|never seen moving|noticed", shown)


NOTICE = """
const dlg = { open:false, close() { this.open = false; } }; page["dlg"] = dlg;
let me = {}, cams = [], pressed = null, clicked = [], asked = 0; const shell = { async postMessage(what) { asked++; if (what === "ask for notices") return "on"; return "ask"; } }, home = () => says.push("home"), show = t => { tab = t; };
const choices = () => {}, fillDays = () => {}, document = { querySelector:q => { const id = +q.match(/data-line="(\\d+)"/)[1]; return shownLines.includes(id) ? { scrollIntoView() {}, click() { clicked.push(id); } } : null; } };
let shownLines = [1, 2], notices = null; const fresh = s => data.live && s > lastSeen() - 90; let load = async () => { data = day([car(1, 57100), car(2, 60000)], [group([1]), group([2])]); data.camera = "Gate"; data.date = "2026-12-31"; };
"""


def notice(steps):
    page = PAGE.read_text()
    code = page[page.index("let clipSoon = 0"):page.index("const READS")].replace("let clipSoon = 0, pressed = null;", "let clipSoon = 0;") + page[page.index("const askMac"):page.index("\n", page.index("const askMac"))]
    code += page[page.index("function noticing"):page.index("// ---- videos being read")]
    return run(NOTICE + code + steps)


def test_a_pressed_notice_opens_the_clip_of_its_alert():
    def n(alert, s, title="Late"):
        return json.dumps({"camera": "Gate", "date": "2026-12-31", "alert": alert, "title": title, "s": s})
    out = notice(f"""cams = [{{ name:"Gate", days:[{{ date:"2026-12-31" }}] }}]; const ask = async () => cams;
        me = null; await fromNotice({n(1, 57100)}); out.push([clicked.length, pressed.alert]); me = {{}};
        dlg.open = true; await fromNotice({n(2, 60000)}); out.push([...clicked], dlg.open, tab);
        await fromNotice({n(99, 57090)}); out.push([...clicked]);
        await fromNotice({n(99, 57090, "Other")}); shownLines = []; await fromNotice({n(1, 57100)}); out.push([...clicked], says.filter(x => /no longer/.test(x[0])).length);
        cams = []; await fromNotice({n(1, 57100)}); out.push(tab, says.filter(x => /no longer/.test(x[0])).length);""")
    assert out[0] == [0, 1]  # kept until the page is ready
    assert out[1:4] == [[2], False, "alerts"]
    assert out[4] == [2, 1]  # the line was written anew and has another number
    assert out[5:7] == [[2, 1], 2] and out[7:] == ["home", 3]


def test_a_notice_waits_for_a_clip_that_is_still_being_made_and_never_opens_another_alert():
    out = notice("""cams = [{ name:"Gate", days:[{ date:"2026-12-31" }] }]; const ask = async () => cams, timers = [], setTimeout = f => timers.push(f), clearTimeout = () => {};
        let ready = false; load = async () => { data = day([car(1, 8950, { picture:ready })], [group([1])]); data.live = true; data.camera = "Gate"; data.date = "2026-12-31"; };
        const n = { camera:"Gate", date:"2026-12-31", alert:1, title:"Late", s:8950 };
        await fromNotice(n); out.push([...clicked], says[says.length - 1][0], timers.length);
        ready = true; await timers[0](); await new Promise(r => setImmediate(r)); out.push([...clicked]);
        await fromNotice({ ...n, title:"At night" }); out.push([...clicked]);""")
    assert out[0] == [] and "in about a minute" in out[1] and out[2] == 1 and out[3] == [1] and out[4] == [1]


def test_the_live_camera_says_whether_this_mac_shows_notices():
    out = notice("""tab = "home"; await askMac(); const p = noticing(); out.push(p.text()); await p.kids[1].onclick(); out.push(notices, says, noticing().text()); notices = "off"; out.push(noticing().text());""")
    assert out[0].endswith("Turn on notices") and out[1:3] == ["on", ["home"]] and out[3].endswith("Try a notice")
    assert "switched off" in out[4] and out[4].endswith("Open System Settings")
