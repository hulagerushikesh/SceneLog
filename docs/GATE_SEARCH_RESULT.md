# Gate search page: test result (2026-12-22)

Plan and target numbers: [planning/GATE_SEARCH.md](../planning/GATE_SEARCH.md),
written before the page was built. The 10 time questions were fixed by rule
in [selection/gate_search_questions.json](../selection/gate_search_questions.json)
before the page existed.

## Verdict: every bar met

| Measure | Bar | Result |
|---|---|---|
| Time questions answered right, using only the page | 10 of 10 | **10 of 10** (5 yes, 5 no) |
| Colour guess right on the test half-hour | at least 80% | **27 of 27** (but see the limits below) |
| Clips that show the vehicle crossing the line | 10 of 10 | **10 of 10** (10 picked at random) |
| Building the page for the hour | under 15 minutes | **under 1 minute** (49 crossings) |
| Filtering on the page | under 1 second | **under 1 millisecond** |
| No recognisable face in the pictures and clips checked | yes | **yes** |

## What the page does

- Shows the hour of camera G336 (2018-03-15, 14:50–15:20 and 15:30–16:00):
  49 crossings, each with a time, In or Out, a colour guess and a picture.
- **From / To** answers "did a vehicle cross between these times?" with a
  plain "Yes: 2 vehicles went out …" or "No vehicle crossed …". **Around**
  shows everything within 2 minutes of a time, closest first.
- It says when it cannot know: a search covering 15:20–15:30 reports "the
  gate was not watched for part of this time: 15:20–15:30 (no video)". It
  would say the same for times when the camera had turned away.
- Clicking a picture plays the 10 seconds around the crossing, with the gate
  line drawn in. People's heads are blurred.
- The whole log can be downloaded as a spreadsheet.
- It is one folder on the laptop, opened in a browser, with no account and
  no internet needed.

## Limits

- **The colour check was easy by design.** White and silver could not be
  told apart on this camera, so they share one colour, "white or silver",
  and the planned answer list accepts a few near colours (for example,
  "blue or black" for a navy minivan). With only five broad colours, 27 of 27
  shows the guess is useful for narrowing a search, not that it names
  colours precisely. It was tuned and tested on one camera on one afternoon.
- **The reference is the builder's own count**, made before these clips were
  run, but not independent.
- **The page is only as good as the gate log.** On these 30 minutes the log
  found all 27 crossings, but a crossing the log misses cannot appear on the
  page, and the page would wrongly say "no vehicle".
- **"Faster than 30 seconds for a person" was not measured with a real
  person.** The builder answered the questions through the page's own boxes.
  The owner trying it would be the real check.
- One camera, daylight, public test video. Nothing here is from a camera the
  owner runs.
