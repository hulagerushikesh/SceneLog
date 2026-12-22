# Fourth step: simple alerts on the gate log

**Started 2026-12-22 at the owner's choice ("simple alerts"). Status: rules
and target numbers written before building. Built and tested once on
2026-12-22: every bar met, 19 of 19 alerts
([test result](../docs/GATE_ALERTS_RESULT.md)).**

## The job, in one line

Instead of someone watching footage, SceneLog shows a short list of alerts,
each with a picture and a 10-second clip, only for the moments the owner
asked about. For example: a vehicle after closing time, the gate getting
busy, or a red car coming in. Each alert has **Useful** and **Not useful**
buttons. "Not useful" hides that alert and stops alerts **like it** (the same
rule, colour and direction), so the list gets quieter over time.

This is the shop or petrol-pump use case in [REAL_WORLD.md](REAL_WORLD.md).
It is built only on the gate log and the colour guess, the two parts that
have passed their tests.

## The rules used for the test (fixed now)

The rules live in one small settings file, which an owner could change.
For the test, they are:

| Rule | Fires when |
|---|---|
| **After hours** | any vehicle crosses, in or out, while the site is "closed": 15:50–16:00 (a pretend closing time, since the test video ends at 16:00) |
| **Busy gate** | the 3rd vehicle within 2 minutes crosses, either way. After that, no new busy alert until the count in the last 2 minutes drops below 3 |
| **Watch list** | a vehicle whose colour guess is red comes **in** |

A crossing that matches two rules gives two alerts. There is no single "right"
alert list, so the expected list is worked out by applying the same rules to
the builder's reference count of the test half-hour (15:30–16:00), with the
reference colour words mapped as in [GATE_SEARCH.md](GATE_SEARCH.md) (red and
maroon are red). This counting rule is fixed now, before anything runs.

## Data: nothing new (₹0)

The same hour of camera G336 (2018-03-15, 14:50–15:20 and 15:30–16:00).
Checked on 15:30–16:00 against the builder's reference. Any adjusting is done
on 14:50–15:20 only.

## What "useful" means (fixed now)

| Measure | Must reach |
|---|---|
| Alerts that should fire (per the reference) and are shown | at least **90%** |
| Alerts shown that the reference agrees with (same rule, within 5 s) | at least **90%** |
| After one "Not useful", no further alert of the same rule, colour and direction is shown, and every other alert stays | yes, in tests and in the browser |
| The choice survives closing and reopening the page | yes |
| Fewer alerts than crossings, so someone reads less than the full log | yes (counted, no fixed number) |
| Building the alerts for the hour | under 1 minute |

**Limits, known now.** This runs on recorded video, so it is not live: the
alerts appear when the log is built, not the moment a car arrives. A live
version needs the camera stream, which is a later step. The reference is the
builder's own count.

## Steps

1. Write this plan and the numbers (done).
2. Build the alert rules and the "like this" muting, with tests.
3. Build the alerts page next to the search page, with Useful / Not useful
   kept between visits.
4. Check it in the browser, score it on 15:30–16:00 once, and record the
   result.
