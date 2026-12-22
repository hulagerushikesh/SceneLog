# Making SceneLog generic: one tool, many jobs

**Proposed 2026-12-22 after the owner said: "our solution should be generic,
as there will be many such problems and with SceneLog we can resolve that".
Status: plan approved by the owner on 2026-12-22 ("Approve the plan").
Built and tested once on 2026-12-22 ([result](../docs/GENERIC_RESULT.md)): the
gate log as a scene gives identical answers; people counting failed (8 of 15);
the plaza stop alert was right, but there was only one stop to check.**

## The idea, in one line

A new job should mean **filling in a short settings file for the camera**,
not writing new code. You draw where to look (a line or an area), say what
to look for (vehicles, people) and what matters (crossing, staying too long,
too many, after hours). The same engine then gives the log, the search page
and the alerts.

## What SceneLog already has, split into parts

| Part | What it does | Generic already? |
|---|---|---|
| See | find and follow people and vehicles in the video | yes |
| Watch-places | a **line** (the gate) | only one line per camera, hard-coded for vehicles |
| Events | crossing in or out, camera turned away | only crossings |
| Rules | after hours, busy, a colour coming in | yes, in a settings file |
| Outputs | log spreadsheet, search page, alerts with Useful / Not useful | built only around the gate |

## What would change

1. **One settings file per camera** (a "scene"), with:
   - **places:** any number of lines and areas, each with a name ("main
     gate", "fuel bay 1", "footpath");
   - **what to look for:** vehicles, people or both, per place;
   - **rules:** as the alerts have now, plus the new kinds below.
2. **Three new kinds of event**, all from following one object while it stays
   in view, so none of them needs telling two vehicles apart:
   - **entered / left an area**;
   - **stayed in an area longer than X minutes** (a car parked at a fuel bay
     too long, a truck at a loading bay, a vehicle stopped in a no-parking
     spot). This covers much of the "time stayed" job without the
     front-versus-back matching that failed;
   - **how many are in an area now** (a queue, a full parking area).
3. **One command** takes a scene file and a video, and builds the log, the
   search page and the alerts for any of these events.
4. The gate log becomes one example scene, and its results must not change.

## How to prove it is generic (numbers fixed before building)

Set up **two new jobs only by writing scene files, with no code change**,
on video already on the laptop (₹0):

| New job | Scene | Must reach |
|---|---|---|
| **People counting on a footpath** (shop footfall) | a line across the footpath at G336, people only | at least 90% of people crossings found, 90% of entries real, against the builder's count on a fresh 10 minutes |
| **Stayed too long** (fuel bay or no-parking) | an area where vehicles stop (for example a drop-off spot or bus stop on one of the cameras already on the laptop, picked from stills before counting); alert after 1 minute | at least 90% of stops longer than 1 minute alerted, 90% of alerts real, against the builder's count on a fresh 10 minutes |
| **The gate log, as a scene file** | the G336 gate | same answers as now: 27 of 27 on the test half-hour |

The exact video, areas and counting rules get written down before any of it
runs, as before.

## The two new jobs, fixed before counting (2026-12-22)

Both are on camera G336, drawn on stills of 15:15–15:20 before any counting
or running:

- **Job 1, people on the footpath:** [selection/scenes/g336_footpath.json](../selection/scenes/g336_footpath.json),
  a line across the footpath where it comes down to the building.
  - Tune: 15:15–15:20.
  - Test: 15:35–15:45 (10 minutes).
  - Reference: the builder counts every person whose feet cross the line,
    and which way, from stills, before SceneLog runs on these places.
  - Pairing: the same as the gate test (at most 5 s apart).
- **Job 2, stopped too long on the drop-off plaza:** [selection/scenes/g336_plaza.json](../selection/scenes/g336_plaza.json),
  the brick plaza in front of the building, with an alert when a vehicle stays
  over 1 minute.
  - Tune: 14:50–15:20.
  - Test: **15:30–16:00**. This is 30 minutes, not the 10 in the table above,
    because stops over 1 minute are rare and 10 minutes would hold only one
    or two.
  - Reference: the builder looks at a still of the plaza every 5 seconds and
    lists each vehicle that stays over 1 minute, with when it arrived and left.
  - An alert counts as real when it falls inside a reference stop (with 10 s
    slack), each stop used once.
- **Made while counting, before running (2026-12-22):**
  - On the footpath, a crowd stood on the line from 15:38:40 to 15:39:55 and
    could not be counted reliably. That span is left out of the score on
    both sides.
  - On the plaza, only **one** stop in the test half-hour is clearly over
    1 minute, and one more is borderline (about 58 s). So the plaza result
    will be **too little evidence** to show 90%, whatever it scores. It
    will still show any false alerts.
  - References: [footpath](../selection/scene_reference/footpath_test.json),
    [plaza](../selection/scene_reference/plaza_test.json).
- The gate scene, [selection/scenes/g336_gate.json](../selection/scenes/g336_gate.json),
  must give the same log as the gate log does now.

## What generic does **not** cover (honest list)

- Anything that needs to know two sightings are the **same vehicle or
  person** after it left the view: pairing In with Out at a gate, or
  repeat visitors. That failed and needs a better recogniser.
- **Small, far-away people and what they do** (someone getting into a car).
  Phase 1 showed this is weak.
- **Night, rain, and cameras that move a lot.** Everything so far is
  daylight video.
- **Live alerts to a phone.** Still recorded video only.

## Rough size

About 2–3 working sessions: rebuild the gate log as a scene, add areas and the three new events with tests, make the two new scenes, count, test once, record the result. No downloads and no cost.
