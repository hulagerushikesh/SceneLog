"""The page's own film player ("Watch the day"), run in Node with a pretend video and a pretend clock."""
import json
import shutil
import subprocess

import pytest

from scenelog.app import PAGE

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run the page's script")

STAND_INS = r"""
const node = () => ({ hidden:true, style:{}, classList:{ add() {}, remove() {} }, attrs:{}, kids:[], heard:{}, textContent:"", disabled:false,
  setAttribute(k, v) { this.attrs[k] = v; }, getAttribute(k) { return this.attrs[k] ?? null; }, removeAttribute(k) { delete this.attrs[k]; },
  append(...x) { this.kids.push(...x); }, prepend(...x) { this.kids.unshift(...x); }, replaceChildren(...x) { this.kids = x; }, focus() {}, showModal() {}, scrollIntoView() {},
  addEventListener(n, f) { (this.heard[n] ??= []).push(f); }, fire(n) { for (const f of this.heard[n] || []) f(); },
  text() { return [this.textContent, ...this.kids.map(k => k.text())].filter(Boolean).join(" "); } });
const page = {}, $ = id => page[id] ??= node(), el = (t, c, text) => Object.assign(node(), { textContent:text ?? "" }), button = (w, f) => Object.assign(el("", "", w), { onclick:f });
let clock = 0, timers = [], current = null, moment = 0;
const setTimeout = (f, ms) => { timers.push({ f, at:clock + ms }); return timers.at(-1); }, clearTimeout = t => { timers = timers.filter(x => x !== t); };
const pass = ms => { const end = clock + ms; for (;;) { const t = timers.filter(x => x.at <= end).sort((a, b) => a.at - b.at)[0]; if (!t) break; clearTimeout(t); clock = t.at; t.f(); } clock = end; };
const asked = [], ahead = [], fetch = async url => { ahead.push(url); return { ok:true }; };
const v = $("vid"); Object.assign(v, { time:0, readyState:0, paused:true, ended:false, seeking:false, play() { v.paused = false; return Promise.resolve(); }, pause() { v.paused = true; v.fire("pause"); },
  load() { v.time = 0; v.readyState = 0; v.paused = true; v.fire("timeupdate"); } });
Object.defineProperty(v, "currentTime", { get:() => v.time, set(x) { v.time = x; v.seeking = true; v.fire("timeupdate"); v.fire("seeking"); v.seeking = false; v.fire("timeupdate"); } });
Object.defineProperty(v, "src", { set(x) { asked.push(x); v.attrs.src = x; v.time = 0; v.readyState = 0; v.fire("timeupdate"); } });
const loads = () => { v.readyState = 1; v.fire("loadedmetadata"); v.readyState = 4; v.fire("loadeddata"); v.fire("canplaythrough"); };
const plays = to => { while (v.time < to) { v.time = Math.min(to, v.time + .25); v.fire("timeupdate"); } };
const and = l => l.length < 2 ? l.join("") : `${l.slice(0, -1).join(", ")} and ${l.at(-1)}`, many = (n, one, more) => `${n} ${n === 1 ? one : more || one + "s"}`, things = (l, n) => many(n, "vehicle");
const at = String, title = e => `car ${e.id}`, never = e => e.kind === "visit" && !e.arrival_seen && !e.leaving_seen, whole = () => true, length = () => 60, long = String;
const checked = [], checkCorners = url => { checked.push(url); };
const clipOf = e => `clip${e.id}`, mend = () => {}, judging = () => {}, unwatched = () => [];
const day = (n, more = {}) => ({ live:false, covered:[[0, 9]], alerts:[], joined:[], entries:Array.from({ length:n }, (_, id) => ({ id, kind:"crossing", start_s:id })),
  film:{ missed:false, clips:Array.from({ length:n }, (_, i) => ({ entry:i, end:false, from:1, to:8, moments:[{ entry:i, end:false, at:4, alerts:[] }] })),
    counts:{ moves:0, crossings:n, stops:0, still:0, alerts:0 } }, ...more });
const nameIs = j => j.alerts[0].name;
const card = () => $("over").kids.map(k => k.text());
let data;
"""


def play(steps):
    page = PAGE.read_text()
    player = page[page.index("// ---- watch the day"):page.index("// ---- fixing a line")]
    r = subprocess.run(["node", "-e", f"{STAND_INS}{player}\n(async () => {{ const out = []; {steps}\nconsole.log(JSON.stringify(out)); }})();"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_a_film_that_is_watched_to_the_end():
    asked, ahead, card = play("""data = day(3); watchDay();
        for (let i = 0; i < 3; i++) { loads(); plays(8); }
        out.push(asked, ahead, card());""")
    assert asked == ["clip0", "clip1", "clip2"] and ahead == ["clip1", "clip2"]
    assert card[:2] == ["That was the day.", "You saw all 3 vehicles going in or out that SceneLog wrote down."]


def test_a_clip_that_never_played_was_not_seen():
    before, loaded, played = play("""data = day(1); Object.assign(data.film.clips[0], { from:0, to:4 }); data.film.clips[0].moments[0].at = 0; watchDay();
        v.fire("timeupdate"); out.push(film.seen.size); loads(); out.push(film.seen.size); plays(1); out.push(film.seen.size);""")
    assert (before, loaded, played) == (0, 0, 1)


def test_a_moment_the_person_jumped_past_was_not_seen():
    jumped, back = play("""data = day(1); watchDay(); loads(); v.currentTime = 6; plays(7); out.push(film.seen.size);
        v.currentTime = 3; plays(5); out.push(film.seen.size);""")
    assert (jumped, back) == (0, 1)


def test_skipping_quickly_asks_only_for_the_clip_where_it_stops():
    asked, ahead, position = play("""data = day(15); watchDay(); loads();
        for (let i = 0; i < 14; i++) { $("after").onclick(); pass(50); }
        pass(1000); loads(); out.push(asked, ahead, film.at);""")
    assert asked == ["clip0", "clip14"] and ahead == ["clip1"] and position == 14


def test_pausing_while_a_clip_is_being_asked_for_does_not_lose_it():
    asked, paused, playing = play("""data = day(3); watchDay(); loads(); $("after").onclick(); halt(); pass(1000); loads(); out.push(asked, v.paused); halt(); out.push(!v.paused);""")
    assert asked == ["clip0", "clip1"] and paused and playing


def test_missing_clips_in_a_row_do_not_end_the_film():
    times, card = play("""data = day(8); watchDay(); const at0 = [];
        for (let i = 0; i < 6; i++) { at0.push(clock); const n = asked.length; v.fire("error"); while (asked.length === n) pass(100); }
        out.push(at0.concat(clock)); for (let i = 0; i < 2; i++) { loads(); plays(8); } out.push(card());""")
    assert times == [0, 2000, 4000, 6000, 6100, 6200, 6300]  # after the third there is no waiting
    assert card[1:3] == ["You saw 2 of the 8 vehicles going in or out that SceneLog wrote down.", "6 clips could not be shown."]


def test_a_clip_that_was_missing_and_then_played_is_not_counted_as_missing():
    first, then = play("""data = day(2); watchDay(); v.fire("error"); $("after").onclick(); pass(300); $("before").onclick(); out.push(film.missing.size); pass(300); loads(); out.push(film.missing.size);""")
    assert (first, then) == (1, 0)


def test_two_alerts_on_one_line_are_both_named_and_counted():
    said, card = play("""data = day(1); data.alerts = [{ id:1, name:"Busy gate" }, { id:2, name:"After hours" }, { id:3, name:"Busy gate" }];
        data.film.clips[0].moments[0].alerts = [1, 2]; data.joined = data.alerts.map(a => ({ alerts:[a] })); watchDay(); out.push($("cap").text()); loads(); plays(8); out.push(card());""")
    assert "Alerts: Busy gate and After hours" in said and "1 more alert is in the diary." in card


def test_the_last_card_counts_joined_alerts_and_how_often_they_went_off():
    both, one, none = play("""const run = (groups, moments) => { data = day(1); data.alerts = groups.flat().map(id => ({ id, name:"Busy gate" }));
            data.joined = groups.map((g, i) => ({ hidden:i === 3, alerts:g.map(id => data.alerts.find(a => a.id === id)) })); data.film.clips[0].moments[0].alerts = moments; watchDay(); loads(); plays(8); return card().join(" "); };
        out.push(run([[1, 2, 3], [4, 5], [6], [7]], [1, 4]), run([[1, 2], [3], [4]], [2]), run([[1, 2, 3]], []));""")
    assert "1 more alert is in the diary. The alerts you saw went off 3 more times." in both  # and nothing about the hidden one
    assert "2 more alerts are in the diary. The alert you saw went off 1 more time." in one
    assert "1 alert is in the diary." in none and "went off" not in none


def test_vehicles_that_stayed_are_only_said_to_be_there_the_whole_time_when_they_were():
    whole, not_sure = play("""for (const all_along of [true, false]) { data = day(1); data.entries.push({ id:8, kind:"visit" }); Object.assign(data.film.counts, { still:1, all_along }); watchDay(); loads(); plays(8); out.push(card().join(" ")); }""")
    assert "1 vehicle was there the whole time." in whole and "1 vehicle was there and not seen coming or going." in not_sure


def test_the_check_on_vehicles_is_only_said_where_it_applies():
    without, said = play("""for (const missed of [false, true]) { data = day(1); data.film.missed = missed; watchDay(); loads(); plays(8); out.push(card().join(" ")); }""")
    assert "In our own checks" not in without and "1 in 4 stops and departures of vehicles." in said


TWO = """data = day(3); data.film.clips = [{ entry:1, end:false, from:0, to:8, moments:[{ entry:0, end:true, at:1, alerts:[] }, { entry:1, end:false, at:4, alerts:[] }] },
    { entry:2, end:false, from:0, to:8, moments:[{ entry:2, end:false, at:4, alerts:[] }] }]; const numbers = () => $("cap").kids.map(k => k.kids.filter(x => typeof x.textContent === "number").map(x => x.textContent)).flat();\n"""


def test_a_clip_with_two_vehicles_is_played_and_asked_ahead_with_the_same_address():
    first, second, numbers, one = play(TWO + """watchDay(); out.push([...asked]); const n = numbers(); reel(1); $("before").onclick(); film.ready.clear(); prepare(0); out.push([asked[0], ahead[0]], n); reel(1); out.push(numbers());""")
    assert first == ["clip1&show=0-end,1-start"] and second == [first[0]] * 2
    assert numbers == [1, 2] and one == []  # a clip about one vehicle needs no number


def test_only_vehicles_are_named_in_the_address_and_numbered():
    address, numbers, said, alone, silent = play(TWO + """data.entries[0].what = "person"; watchDay(); out.push(asked[0], numbers(), !$("corners").hidden);
        data.entries[1].what = "person"; reel(0); out.push(asked.at(-1), $("corners").hidden);""")
    assert (address, numbers, said) == ("clip1&show=1-start", [], True) and (alone, silent) == ("clip1", True)


def test_the_numbers_go_by_the_time_scenelog_wrote_then_by_line():
    address, numbers, corrected, tied = play(TWO + """const [a, b] = data.film.clips[0].moments; a.end = false; data.entries[1].start_s = 5; data.entries[0].start_s = 5; data.film.clips[0].moments = [b, a];
        watchDay(); out.push(asked[0], numbers()); $("dlg").close = () => {}; data.entries[0].start_s = 3; data.entries[0].original = { start_s:9 }; watchDay(); out.push(asked[1], numbers());""")
    assert (address, numbers) == ("clip1&show=0-start,1-start", [2, 1]) and (corrected, tied) == ("clip1&show=1-start,0-start", [1, 2])


def test_the_words_and_numbers_go_when_the_clip_played_shows_other_corners():
    page = PAGE.read_text()
    check = page[page.index("async function checkCorners"):page.index("// ---- watch the day")]
    r = subprocess.run(["node", "-e", """const run = async (says, playing) => { let gone = 0; const parts = { corners:{ hidden:false }, vid:{ getAttribute:() => playing } }, $ = id => parts[id], document = { querySelectorAll:() => [{ remove:() => gone++ }] };
        const fetch = async () => { if (!says) throw new Error("away"); return { headers:{ get:() => says } }; };
        """ + check + """await checkCorners("a"); return [parts.corners.hidden, gone]; };
        (async () => console.log(JSON.stringify([await run("other", "a"), await run("as asked", "a"), await run("other", "b"), await run("", "a")])))();"""], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [[True, 1], [False, 0], [False, 0], [False, 0]]  # not when another clip plays by now


def test_every_clip_with_corners_is_checked_once():
    (checked,) = play(TWO + """data.entries[2].what = "person"; watchDay(); reel(1); reel(0); out.push(checked);""")
    assert checked == ["clip1&show=0-end,1-start"] * 2  # and the clip about a person is not


def test_the_same_vehicle_coming_and_going_in_one_clip_has_one_mark():
    address, numbers = play(TWO + """data.film.clips[0].moments[0] = { entry:1, end:true, at:1, alerts:[] }; watchDay(); out.push(asked[0], numbers());""")
    assert address == "clip1&show=1-end" and numbers == []


def test_the_words_about_the_corners_are_not_on_the_last_card():
    during, after = play("""data = day(1); watchDay(); out.push($("corners").hidden); loads(); plays(8); out.push($("corners").hidden);""")
    assert (during, after) == (False, True)
