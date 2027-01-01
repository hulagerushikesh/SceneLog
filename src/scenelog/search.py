"""Reads a search typed in plain words, such as "white van after 3".

No model and no guessing in silence: a fixed list of words is known, and every
word that is not known is said back, so nobody takes a half-understood search for
the whole answer. What was understood is shown in the diary's own filters.
"""
from __future__ import annotations

import datetime as dt
import re
from difflib import get_close_matches

from .looks import colour_of
from .moments import cut, whole
from .paint_rule import NAMES

# word -> what the diary calls it. A van is written down as a car or a truck, so both are shown.
KINDS = {**dict.fromkeys(("car", "suv", "sedan", "jeep", "taxi", "cab", "hatchback"), ("car",)),
         **dict.fromkeys(("truck", "lorry", "tanker"), ("truck",)), **dict.fromkeys(("van", "minivan", "pickup"), ("car", "truck")),
         **dict.fromkeys(("bus", "minibus"), ("bus",)), **dict.fromkeys(("motorcycle", "motorbike", "bike", "scooter", "scooty"), ("motorcycle",)),
         **dict.fromkeys(("person", "people", "pedestrian", "visitor", "somebody", "someone", "anybody", "anyone"), ("person",)),
         "vehicle": ("vehicle",), "2-wheeler": ("motorcycle",), "4-wheeler": ("car", "truck")}  # any of them, people left out
COLOURS = {"white": NAMES[0], "silver": NAMES[0], "black": "dark", "dark": "dark", "grey": "grey", "gray": "grey", "red": "red",
           "maroon": "red", "blue": "blue", "navy": "blue", "beige": "beige", "cream": "beige", "gold": "beige", "golden": "beige"}
OTHER_COLOURS = {"green", "yellow", "orange", "brown", "pink", "purple", "violet"}
OTHER_KINDS = {"rickshaw", "auto", "autorickshaw", "tempo", "tractor", "ambulance", "bicycle", "cycle", "trolley", "forklift", "crane", "trailer",
               "man", "men", "woman", "women", "boy", "girl", "child", "children", "kid", "driver", "guard"}
DID = {"in": r"(?:went|gone|go|goes|going|come|comes|came|coming|drove|driving) in(?:to|side)?|enter(?:s|ed|ing)?|arriv(?:e|es|ed|ing|al|als)|came|coming",
       "out": r"(?:went|gone|go|goes|going|come|comes|came|coming|drove|driving) (?:out|away)|exit(?:s|ed|ing)?|le(?:ft|ave|aves|aving)|depart(?:s|ed|ing|ure|ures)?",
       "stopped": r"stop(?:s|ped|ping)?|park(?:s|ed|ing)?|wait(?:s|ed|ing)?|stay(?:s|ed|ing)?|stood|standing"}
FILLER = set("a an the any all every some show me find search look see seen saw spot spotted did do does was were is are has have had there that "
             "went gone go goes drove driving which who when what where with of in on at to from by for and or please it its this these those between during while then came "
             "how many here list colour colours color colored coloured day clock oclock video diary camera list give get tell us my our i we you be been".split())
ONES = dict(zip("one two three four five six seven eight nine ten eleven twelve".split(), range(1, 13)))
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
WEEKDAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
PARTS = {"morning": (5 * 3600, 12 * 3600), "afternoon": (12 * 3600, 17 * 3600), "evening": (17 * 3600, 21 * 3600),
         "night": (21 * 3600, 86399), "tonight": (21 * 3600, 86399)}
MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
# a clock time; a bare number only counts after a word such as "after", and never when it counts something
CLOCK = r"(\d{1,2})(?:[:.](\d{2}))? ?(am|pm)?(?![\d:]|\.\d| ?(?:min|hour|hr|sec|day|week|month|times?\b))(?: ?o'?clock)?"
AFTER, BEFORE, NEAR = r"after|since|from|past|starting", r"before|until|till|upto|up to|by", r"around|about|near|at|close to"
DAY_S = 86399

Clock = tuple[int, int, str | None]


def _single(word: str) -> str:
    """The word without its plural end."""
    if word in ("bus", "people"):
        return word
    return word[:-2] if word in ("buses", "minibuses") else "lorry" if word == "lorries" else word[:-1] if word.endswith("s") else word


KNOWN = sorted({*KINDS, *COLOURS, *OTHER_COLOURS, *OTHER_KINDS, *PARTS, *WEEKDAYS, *FILLER, "today", "yesterday", "after", "before", "around",
                "longest", "shortest", "longer", "shorter", "first", "last", "latest", "earliest", "minutes", "minute", "hours", "hour", "seconds", "least", "most", "less", "more", "than", "over", "under", "above", "below",
                "arrived", "entered", "stopped", "parked", "leaving", "noon", "midnight", "cars", "trucks", "vans", "buses", "vehicles", "bikes"})


def _spelled(word: str) -> str:
    """The known word a longer word was surely meant to be, or the word itself."""
    if len(word) < 4 or not word.isalpha() or _single(word) in KNOWN or word[:3] in MONTHS:
        return word
    near = [w for w in get_close_matches(word, KNOWN, 3, 0.84) if w[0] == word[0] and len(w) >= 4]
    return near[0] if near else word


def _times(text: str) -> tuple[dict, str]:
    """({after, before, near} as clock times, the rest of the text)."""
    got: dict[str, Clock] = {}

    def clock(m: re.Match, at: int) -> Clock | None:
        h, minute = int(m[at]), int(m[at + 1] or 0)
        return (h, minute, m[at + 2]) if h < 24 and minute < 60 and not (m[at + 2] and not 1 <= h <= 12) else None

    def both(m: re.Match) -> str:
        a, b = clock(m, 1), clock(m, 4)
        if a is None or b is None:
            return m[0]
        got["after"], got["before"] = a, b
        return " "

    def one(name: str):
        def put(m: re.Match) -> str:
            c = clock(m, 1)
            if c is None or name in got:
                return m[0]
            got[name] = c
            return " "
        return put

    text = re.sub(rf"\b(?:(?:between|from) )?{CLOCK} ?(?:to|till|until|and|-) ?{CLOCK}", lambda m: both(m) if re.match(r"between|from", m[0])
                  or m[3] or m[6] or m[2] or m[5] or not re.search(r"and", m[0]) else m[0], text, count=1)
    for name, words in (("after", AFTER), ("before", BEFORE), ("near", NEAR)):
        text = re.sub(rf"\b(?:{words}) {CLOCK}", one(name), text)
    # with no word before it, only what is surely a time: "3 pm", "15:20"
    text = re.sub(rf"\b(?=\d{{1,2}}(?:[:.]\d{{2}}| ?[ap]m)){CLOCK}", one("near"), text)
    return got, text


UNIT = r"(s|sec|second|m|min|minute|h|hr|hour)s?\b"
AMOUNT = rf"(\d{{1,3}}(?:\.\d+)?|half an?|an?) ?{UNIT}"
LONGER, SHORTER = r"longer than|more than|greater than|over|above|at least|minimum|for", r"shorter than|less than|under|below|at most|maximum"
PICKS = {"longest": "longest", "shortest": "shortest", "first": "first", "earliest": "first", "last": "last", "latest": "last"}


def _seconds(number: str, unit: str) -> float:
    n = 0.5 if number.startswith("half") else 1 if number in ("a", "an") else float(number)
    return n * {"s": 1, "m": 60, "h": 3600}[unit[0]]


def _length(text: str) -> tuple[float | None, float | None, str]:
    """(at least, at most) seconds, "longer than 10 minutes", and the rest of the text."""
    m = re.search(rf"\b(?:for )?between (\d{{1,3}}) (?:and|to) (\d{{1,3}}) ?{UNIT}", text)
    if m:
        return _seconds(m[1], m[3]), _seconds(m[2], m[3]), text[:m.start()] + " " + text[m.end():]
    got: list[float | None] = [None, None]
    for i, words in enumerate((LONGER, SHORTER)):
        m = re.search(rf"\b(?:for )?(?:{words}) {AMOUNT}(?: or (?:more|longer|less))?", text)
        if m:
            got[i], text = _seconds(m[1], m[2]), text[:m.start()] + " " + text[m.end():]
    return got[0], got[1], text


def _pick(text: str) -> tuple[str | None, int, str]:
    """("longest", "shortest", "first" or "last", how many, the rest of the text)."""
    m = re.search(rf"\b(?:(\d{{1,2}}) )?({'|'.join(PICKS)})\b(?: (\d{{1,2}})\b(?![:.]\d| ?[ap]m))?(?! ?(?:\d+ )?(?:{UNIT}|day|night|week|month))", text)
    return (PICKS[m[2]], int(m[3] or m[1] or 1) or 1, text[:m.start()] + " " + text[m.end():]) if m else (None, 1, text)


def _day(text: str, today: dt.date) -> tuple[dict | None, str]:
    """({date} or {month, day} or {weekday}, the rest of the text)."""
    for word, back in (("today", 0), ("yesterday", 1)):
        if re.search(rf"\b{word}\b", text):
            return {"date": today - dt.timedelta(days=back)}, re.sub(rf"\b{word}\b", " ", text)
    m = re.search(rf"\b(?:on )?(\d{{1,2}})(?:st|nd|rd|th)? (?:of )?{MONTH}\b(?: (\d{{4}}))?", text)
    n = None if m else re.search(rf"\b(?:on )?{MONTH} (\d{{1,2}})(?:st|nd|rd|th)?\b(?! ?[ap]m|:)(?: (\d{{4}}))?", text)
    if m or n:
        d, month, year = (m[1], m[2], m[3]) if m else (n[2], n[1], n[3])
        got, whole = {"month": MONTHS.index(month) + 1, "day": int(d), "year": int(year) if year else None}, m or n
        return got, text[:whole.start()] + " " + text[whole.end():]
    m = re.search(rf"\b(?:on |last )?({'|'.join(WEEKDAYS)})s?\b", text)
    return ({"weekday": WEEKDAYS.index(m[1])}, text[:m.start()] + " " + text[m.end():]) if m else (None, text)


def understand(text: str, cameras: list[str] = (), today: dt.date | None = None) -> dict:
    """What a typed search asks for: kinds, colours, did, times, part of the day, camera, day,
    ``unknown`` words and ``notes`` about what the diary cannot tell."""
    text = " " + re.sub(r"\s+", " ", re.sub(r"[?!,;\"“”]", " ", text.lower().replace("’", "'"))) + " "
    camera = next((c for c in sorted(cameras, key=len, reverse=True) if re.search(rf"(?<!\w){re.escape(c.lower())}(?!\w)", text)), None)
    if camera:
        text = re.sub(rf"(?:\b(?:in|at|on|from|near) (?:the )?)?(?<!\w){re.escape(camera.lower())}(?!\w)", " ", text, count=1)
    text = re.sub(r"\b([ap])\.? ?m\b\.?", r"\1m", text).replace("–", "-")
    text = " ".join(_spelled(w) for w in text.split())
    text = re.sub(rf"\b({'|'.join(ONES)})\b", lambda m: str(ONES[m[1]]), text)
    text = re.sub(r"\b([24])[ -]?wheeler", r"\1-wheeler", re.sub(r"\bo clock\b", "o'clock", text))
    for said, minutes in (("fifteen", 15), ("thirty", 30), ("forty[ -]5", 45)):
        text = re.sub(rf"\b(\d{{1,2}}) {said}\b", rf"\1:{minutes}", text)
    text = re.sub(r"\b(half|quarter) past (\d{1,2})\b", lambda m: f"{m[2]}:{'30' if m[1] == 'half' else '15'}", text)
    text = re.sub(r"\bquarter to (\d{1,2})\b", lambda m: f"{(int(m[1]) - 2) % 12 + 1}:45", text)
    text = re.sub(r"\b(?:12 )?(?:noon|midday)\b", "12:00 pm", re.sub(r"\b(?:12 )?midnight\b", "12:00 am", text))
    day, text = _day(text, today or dt.date.today())
    at_least, at_most, text = _length(re.sub(r"\bwhich 1\b", "which", text))
    pick, count, text = _pick(text)
    times, text = _times(text)
    part = next((p for p in PARTS if re.search(rf"\b{p}\b", text)), None)
    if part:
        text = re.sub(rf"\b(?:(?:in|at|during) )?(?:the )?{part}\b", " ", text)
    did: list[str] = []
    for name, words in DID.items():
        if re.search(rf"\b(?:{words})\b", text):
            text = re.sub(rf"\b(?:{words})\b", " ", text)
            did.append(name)
    kinds, colours, notes, unknown = [], [], [], []
    if len(did) > 1:
        notes.append("SceneLog can look for coming, going or stopping, one at a time, so all of them are shown.")
    for word in re.findall(r"[24]-wheelers?|[^\s-]+", text):
        w = _single(word)
        if word in FILLER:
            continue
        if w in KINDS or word in KINDS:
            kinds += KINDS.get(w) or KINDS[word]
            if w in ("van", "minivan", "pickup"):
                notes.append(f"SceneLog writes a {w} down as a car or a truck, so both are shown.")
        elif word in COLOURS:
            colours.append(COLOURS[word])
        elif word in OTHER_COLOURS:
            notes.append(f"SceneLog cannot tell {word}, so every colour is shown.")
        elif w in OTHER_KINDS or word in OTHER_KINDS:
            notes.append(f"SceneLog cannot tell “{word}”. It knows cars, trucks, buses, motorcycles and people.")
        else:
            unknown.append(word)
    if colours and any("every colour" in n for n in notes):
        notes = [n.replace(", so every colour is shown", "") for n in notes]
    if unknown:
        notes.insert(0, f"SceneLog did not understand {', '.join(f'“{w}”' for w in unknown)} and left it out.")
    return {"kinds": list(dict.fromkeys(kinds)), "colours": list(dict.fromkeys(colours)), "did": did[0] if len(did) == 1 else None, "times": times, "part": part,
            "at_least": at_least, "at_most": at_most, "pick": pick, "count": count, "camera": camera, "day": day, "unknown": unknown, "notes": list(dict.fromkeys(notes))}


def _choices(c: Clock) -> list[int]:
    """The seconds of the day a clock time can stand for."""
    h, m, half = c
    if half:
        return [(h % 12 + 12 * (half == "pm")) * 3600 + m * 60]
    return [h * 3600 + m * 60] if h == 0 or h > 12 else [(h % 12) * 3600 + m * 60, (h % 12 + 12) * 3600 + m * 60]


def _likely(c: Clock, watched: tuple[float, float] | None) -> int:
    """"3" is the one there is video of; with both or neither, 3 in the afternoon and 9 in the morning."""
    options = _choices(c)
    inside = [t for t in options if watched and watched[0] <= t <= watched[1]]
    return (inside if len(inside) == 1 else options[1:] if len(options) > 1 and c[0] in (12, 1, 2, 3, 4, 5, 6) else options)[0]


def span_of(asked: dict, watched: tuple[float, float] | None) -> dict:
    """{span, from, to, around} for the diary's own time filter, for a day watched from ``watched[0]`` to ``[1]``."""
    t, none = asked["times"], {"span": "", "from": None, "to": None, "around": None}
    if "after" in t and "before" in t:
        a, b = _likely(t["after"], watched), _likely(t["before"], watched)
        if b <= a:  # "from 11 to 1", "from 3 to 4 pm": the nearest pair that runs forward
            pairs = [(y - x, x, y) for x in _choices(t["after"]) for y in _choices(t["before"]) if y > x]
            _, a, b = min(pairs, default=(0, a, b))
        elif t["before"][2] and not t["after"][2]:
            a = max((x for x in _choices(t["after"]) if x < b), default=a)
        return none | {"span": "between", "from": a, "to": b}
    if "near" in t:
        return none | {"span": "around", "around": _likely(t["near"], watched)}
    if "after" in t:
        return none | {"span": "after", "from": _likely(t["after"], watched)}
    if "before" in t:
        return none | {"span": "before", "to": _likely(t["before"], watched)}
    if asked["part"]:
        a, b = PARTS[asked["part"]]
        return none | {"span": "between", "from": a, "to": b}
    return none


def fits(e: dict, asked: dict, span: dict) -> bool:
    """Whether a diary line is one that was asked for; the page's own filters give the same lines."""
    sort = "person" if e["what"] == "person" else (e["detail"].get("look") or {}).get("kind") or "vehicle"
    kinds, crossing = asked["kinds"], e["kind"] == "crossing"
    if kinds and sort not in kinds and not ("vehicle" in kinds and sort != "person"):
        return False
    if asked["colours"] and (sort == "person" or colour_of(e["detail"].get("look")) not in asked["colours"]):
        return False
    came = e["direction"] == "in" if crossing else e["kind"] == "stay" or bool(e["arrival_seen"])
    went = e["direction"] != "in" if crossing else e["kind"] == "stay" or bool(e["leaving_seen"])
    if (asked["did"] == "in" and not came) or (asked["did"] == "out" and not went) or (asked["did"] == "stopped" and crossing):
        return False
    if (asked["at_least"] is not None and (crossing or _stay(e) < asked["at_least"])) \
            or (asked["at_most"] is not None and (not whole(e) or _stay(e) > asked["at_most"])):
        return False
    lo, hi = (max(0, span["around"] - 120), span["around"] + 120) if span["around"] is not None else (span["from"], span["to"])
    if lo is None and hi is None:
        return True
    lo, hi = 0 if lo is None else lo, DAY_S if hi is None else hi
    first, last = e["start_s"], e["start_s"] if crossing else e["end_s"] if e["end_s"] is not None else float("inf")
    if asked["did"] == "in":
        last = first
    if asked["did"] == "out":
        first = last
    return last >= lo and first <= hi


def _stay(e: dict) -> float:
    """How long it was seen there; if its coming or going was not seen, it was there longer than this."""
    return (e["end_s"] if e["end_s"] is not None else e["start_s"]) - e["start_s"]


def picked(lines: list[dict], asked: dict) -> list[dict]:
    """"The longest", "the last 3": those of the lines that fit. The page's own picking gives the same lines."""
    pick, n = asked["pick"], asked["count"]
    if pick is None:
        return lines
    if pick in ("longest", "shortest"):  # those that are as long as each other come together
        sign = -1 if pick == "longest" else 1
        ranked = sorted((e for e in lines if (e["kind"] != "crossing" if pick == "longest" else whole(e))), key=lambda e: sign * _stay(e))
        return [e for e in ranked if sign * _stay(e) <= sign * _stay(ranked[min(n, len(ranked)) - 1]) + 1]

    def when(e: dict) -> float:
        left = e["kind"] != "crossing" and e["leaving_seen"] and (asked["did"] == "out" or not e["arrival_seen"])
        return e["end_s"] if e["end_s"] is not None and (left or (asked["did"] == "out" and e["kind"] == "stay")) else e["start_s"]

    moved = [e for e in lines if e["kind"] != "visit" or e["arrival_seen"] or e["leaving_seen"]]  # not what stood there all along
    ranked = sorted(moved or lines, key=when)
    return ranked[:n] if pick == "first" else ranked[-n:]


def _is_day(date: str, day: dict) -> bool:
    d = dt.date.fromisoformat(date)
    if "date" in day:
        return d == day["date"]
    if "weekday" in day:
        return d.weekday() == day["weekday"]
    return (d.month, d.day) == (day["month"], day["day"]) and day["year"] in (None, d.year)


def _day_words(day: dict) -> str:
    if "weekday" in day:
        return f"a {WEEKDAYS[day['weekday']].capitalize()}"
    d = day.get("date")
    month, number, year = (d.month, d.day, d.year) if d else (day["month"], day["day"], day["year"])
    return f"{number} {MONTHS[month - 1].capitalize()}{f' {year}' if year else ''}"


def find(store, text: str, camera: str, date: str, today: dt.date | None = None) -> dict:
    """The diary's filters for a typed search, the camera and day to show, and how many fit on other days."""
    cams = store.cameras()
    asked = understand(text, [c["name"] for c in cams], today)
    days = {c["name"]: [d["date"] for d in c["days"]] for c in cams}  # newest first
    places = [(c, d) for c in days if asked["camera"] in (None, c) for d in days[c] if asked["day"] is None or _is_day(d, asked["day"])]
    notes = list(asked["notes"])
    if not places:
        what = " of ".join(x for x in (f"for {_day_words(asked['day'])}" if asked["day"] else "", asked["camera"] or "") if x)
        notes.insert(0, f"There is no diary {what}, so this is another day." if asked["day"] else f"There is no diary {what} yet.")
        places = [(c, d) for c in days for d in days[c]]
    here = (camera, date) if (camera, date) in places else next((p for p in places if p[0] == camera), None) \
        or max(places, key=lambda p: p[1], default=(camera, date))
    lines: dict[tuple, list] = {}
    for e in store.diary():
        lines.setdefault((e["camera"], e["date"]), []).append(e)

    def on(place: tuple[str, str]) -> tuple[dict, int]:
        runs = {r["id"]: r for r in store.recordings(*place)}
        parts = [s for r in runs.values() for s in r["sources"]]
        for e in lines.get(place, []):
            e |= cut(e, runs[e["recording_id"]])
        watched = (min(s["start_s"] for s in parts), max(s["end_s"] for s in parts)) if parts else None
        span = span_of(asked, watched)
        return span, len(picked([e for e in lines.get(place, []) if fits(e, asked, span)], asked))

    span, n = on(here)
    others = [{"camera": c, "date": d, "n": k} for c, d in places if (c, d) != here and (k := on((c, d))[1])]
    return {"camera": here[0], "date": here[1], "kinds": asked["kinds"], "colours": asked["colours"], **{k: asked[k] for k in ("did", "at_least", "at_most", "pick", "count")}, **span,
            "n": n, "notes": notes, "others": sorted(others, key=lambda o: o["date"], reverse=True)}
