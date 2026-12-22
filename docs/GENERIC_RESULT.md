# Generic SceneLog: test result (2026-12-22)

Plan, approved by the owner: [planning/GENERIC.md](../planning/GENERIC.md).
The scene files, references and test rules were fixed before the scenes
were run on the test video.

## Verdict: the engine is generic; people counting failed; the plaza job has too little evidence

| Job (set up only with a scene file) | Bar | Result |
|---|---|---|
| **Gate log as a scene** | same answers as before | **49 of 49 crossings identical** (27 of 27 on the test half-hour); gate alerts still 19 of 19 |
| **People counting on the footpath** (15:35–15:45) | 90% found, 90% real | **fail: 8 of 15 found (53%), 8 of 12 entries real (67%)**; direction right for 7 of 8 |
| **Stopped over 1 minute on the plaza** (15:30–16:00) | 90% found, 90% real | **1 of 1 found, 1 of 1 alerts real, no false alerts in 30 minutes**, but only one such stop, so this shows little |

## What now works for any camera

- **One settings file per camera** ("scene"): lines and areas, what to look
  for at each (vehicles, people), and alert rules. Examples:
  [gate](../selection/scenes/g336_gate.json),
  [footpath](../selection/scenes/g336_footpath.json),
  [plaza](../selection/scenes/g336_plaza.json).
- **Events:** crossing a line (in or out, with your own words such as "toward
  building"), and staying in an area (from–to, how long), with stays joined
  across back-to-back video files.
- **Alert rules:** after hours, busy, watch for a colour, and **stayed longer
  than X minutes**. Any rule can be limited to one place.
- **One run and one page build per scene:** the same search page and alerts
  page now serve the gate, the footpath and the plaza. "Not useful" muting
  works as before.

## Why people counting failed

- The detector rarely finds people on the far side of the line. They are
  smaller there, and two poles stand on the path right at the line. So
  most crossings must be guessed from where a person is first or last seen.
  This was tuned on 15:15–15:20, where it got 6 of 6 crossings, but on the
  test it found about half.
- The spot is a waiting area at school pickup. People stand on and near the
  line, so even the builder could not count one 75-second stretch, which was
  left out.
- Phase 1 already showed that small or far-away people are SceneLog's weak
  point. A line where people are bigger and do not stop, or a better person
  detector, would be needed.

## Other limits seen

- **The plaza list has a phantom stop:** a second "stayed 44 s" entry during
  the red car's real stop, most likely the same car tracked twice. It was
  under 1 minute, so it caused no alert.
- **The colour guess was tuned on the gate road only.** On the plaza it
  sometimes calls a white pickup "blue" (shade). Colour on new scenes should
  be treated as rough.
- The reference counts are the builder's own. One camera, one afternoon,
  daylight, public test video. Not live.
