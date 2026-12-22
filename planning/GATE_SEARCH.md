# Third step: a search page for the gate log

**Started 2026-12-22 at the owner's go-ahead ("Build search page"). Status:
plan and target numbers written before the page was built. Built and tested
once on 2026-12-22: every bar met
([test result](../docs/GATE_SEARCH_RESULT.md)).** The owner plans
the LinkedIn post for the second week of January 2027; this page is meant to
be ready before then.

## The job, in one line

A person with a question about the gate, such as "did a car come in around
15:42?" or "when did the red car leave?", opens one page, narrows the log by
time, direction or colour, sees a small picture of each vehicle, and clicks
to watch the 10 seconds of video around that moment.

This serves the insurance or dispute use case in
[REAL_WORLD.md](REAL_WORLD.md). It is built only on the gate log, which is
the one part that works so far (13 of 13 crossings on the fresh test, 27 of 27
on the time-stayed half-hour).

## What the page has

- One row per crossing: clock time, In or Out, a colour guess, a picture of
  the vehicle and a "play" button that opens a short clip (from 4 s before to
  6 s after the crossing).
- Search boxes: a time ("15:42" shows the crossings within 2 minutes,
  closest first), In / Out / both, and colour.
- A line on top: how many went in and how many went out in the hour, and the
  times when the camera was not watching the gate (none on this camera).
- A link to the same log as a spreadsheet file.
- Everything is on the laptop: one folder that opens in a browser, with no
  account and no internet.
- People's heads are blurred in every picture and clip (using the person
  boxes the detector already found), in case the page is shown to anyone.

## Data: nothing new (₹0)

The hour of camera G336 already on the laptop: 2018-03-15, 14:50–15:20 and
15:30–16:00 (49 crossings).

## The colour guess

The colour is guessed from the vehicle's pixels. The six colours are white,
silver/grey, black, red, blue and beige. The guess is tuned on the 22
crossings of 14:50–15:20 and checked once on the 27 crossings of 15:30–16:00
against the builder's descriptions, which were written on 2026-12-22 before
any colour guessing existed. These are the answers counted as right, fixed
now:

| Builder's description | Counted as right |
|---|---|
| white … , coach bus | white |
| silver … , silver-beige | silver/grey or white |
| black … | black |
| red, maroon | red |
| blue-grey | blue or silver/grey |
| navy, dark blue | blue or black |
| tan, champagne | beige or silver/grey |

**Change made while tuning (2026-12-22, before the test half-hour was
checked):** on this camera white and silver vehicles could not be told apart
(shadows give everything a blue cast), so they became one colour, "white or
silver". The six colours are now five: white or silver, beige, red, blue,
black. In the table above, "white" and "silver/grey" both now mean "white or
silver". This makes the check easier for white vehicles than first planned,
and the result will say so. On the 22 tuning crossings the final rules got
22 right; they are frozen from here.

## What "useful" means (fixed now)

| Measure | Must reach |
|---|---|
| **Time questions:** 10 questions "did a vehicle go in/out between hh:mm and hh:mm?", 5 where the reference says yes and 5 where it says no, chosen by a fixed rule (below) before the page exists; the page's answer is right | **10 of 10** |
| **Colour guess** right on the test half-hour (27 vehicles) | at least **80%** |
| **Clips:** in 10 clips picked at random, the vehicle is seen crossing the line | **10 of 10** |
| **Speed:** building the page for the hour takes under 15 minutes; the page shows filter results in under 1 second | yes |
| **Privacy:** no face can be recognised in any picture or clip checked above | yes |

**Rule for the 10 time questions** (fixed now): all are about the test
half-hour, using the builder's reference marks. The "yes" questions take the
reference marks numbered 3, 8, 13, 18 and 23 (by time) and ask for the
2-minute window starting 1 minute before each mark, in that mark's direction.
The "no" questions take the five longest gaps between marks and ask, for a
1-minute window in the middle of each gap, whether any vehicle crossed
either way.

## Steps

1. Write this plan and the numbers (done).
2. Build the page maker: pictures, clips, colour guess and the page.
3. Tune the colour guess on 14:50–15:20 only.
4. Build the page for the hour, open it in the browser, and answer the 10
   questions using only the page.
5. Score the colour guess on 15:30–16:00 once, check 10 clips, and record
   the result.
