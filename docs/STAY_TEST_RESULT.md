# Time-stayed step: test result (2026-12-22)

Plan and target numbers: [planning/TIME_STAYED.md](../planning/TIME_STAYED.md),
written before the matching was run on real video.

## Verdict: not enough evidence, and the matching does not work yet

On the test half-hour (G336, 2018-03-15, 15:30–16:00), the builder's
reference has only **2 true pairs**: vehicles seen going in and then coming out
through the gate. Both are trips by the same silver crossover. The plan says
fewer than 5 true pairs is "not enough evidence", so this is **not a pass**.
Apart from that rule, the matching itself also failed:

| Measure | Bar | Result |
|---|---|---|
| True pairs matched correctly (both crossings in the log) | 80% | **0 of 2** |
| Matches that are correct | 90% | **0 of 1** |
| Time stayed within 10 s | 95% | no correct match to measure |
| Matching time vs the gate log's detection time | at most 10% | **0.4%** (10 s for 30 minutes) |

SceneLog made one match: a silver-beige sedan in at 15:40:53, out at 15:49:03
(stayed 8 min 10 s). The reference gives these two different ids. Even when
making the reference, the builder could not tell whether they were the same
car, so the match counts as wrong, but it may in fact be right.

## What worked: the gate log itself

On these 30 new minutes, the gate log found **all 27 crossings** in the
builder's count, with **no extra entries** and **every direction right**.
This adds to the 13 of 13 from the fresh gate test. The builder made the
count before the log ran on these clips, but it is still the builder's own
count and is not independent.

## Why the matching failed

- **Front versus back.** At this gate, a car going in shows its front and
  side, and a car going out shows its back and side. Colour and outline
  change a lot between the two views. Different cars of the same colour were
  often closer than the same car seen both ways. On the tuning half-hour, the
  true pairs scored 0.54 and 0.64, while wrong candidates scored 0.55–0.68.
- **The safe setting refuses almost everything.** A match is kept only when
  it is clearly better than the next best one, and that almost never happened.
  On the tuning half-hour it made **0 matches** (0 right, 0 wrong). Switching
  that check off gave **6 matches, of which 5 were wrong** (for example, a
  silver crossover "left" as a grey sedan). So the settings were not loosened.
- **This road is not a closed yard.** Many vehicles crossed twice in the same
  direction: a white pickup, a black Expedition, a maroon sedan and a
  blue-grey sedan each went in twice, and a coach bus and a navy minivan each
  went out twice. The area behind the gate is a loop with another way out, so
  most visits have no matching crossing to find. A warehouse with one gate
  would not have this problem.

## What it would take

1. **Video of a real one-gate site**, where every vehicle that enters must
   leave through the same gate. This is the most important change: without
   it there are too few true pairs to test anything.
2. **A better way to tell vehicles apart**: for example, a small
   vehicle-recognition model that is trained to match front and back views,
   or a number-plate reader where that is allowed. Either one is a new model
   and needs the owner's approval to download.

## Run notes

- 9 new clips were downloaded (2.14 GB, ₹0, approved by the owner). The
  connection dropped twice; the download picked up where it stopped and every
  file matched its listed size.
- The gate log ran in two parts (39 minutes and 25 minutes). Detection was
  slower than real time on some clips, up to 15 minutes for a 5-minute clip,
  because other programs on the laptop were busy at the same time. Peak memory
  stayed well under 4 GB.
- The matching settings were frozen after the tuning half-hour, before the
  test half-hour was run, and the test was run once.
