# Gate log test result

**2026-12-21.** The frozen gate log ran once on the 4 test clips (cameras
G339 and G336, 20 minutes of video). Its settings were not changed after
that run.

## Result in one line

**Not a clean pass.** On the three clips where the camera stays still, the
log got **every crossing right (10 of 10, right direction, on time, no false
entries)**. On the fourth clip the camera pans and zooms, and the log made
2 false entries and missed 1 crossing. Over all 4 clips that misses one bar:
83% of entries were real, against 90% needed. The reference count was made by
the builder, so it is **not independent** (see below).

## Score against the builder's count (frozen pairing rule)

| Measure | Bar | All 4 clips | 3 steady-camera clips |
|---|---|---|---|
| Crossings found | 90% | **10 of 11 (91%)** ✓ | 10 of 10 (100%) ✓ |
| Log entries that are real | 90% | **10 of 12 (83%)** ✗ | 10 of 10 (100%) ✓ |
| Direction right | 95% | **10 of 10 (100%)** ✓ | 10 of 10 ✓ |
| Within 3 s | 90% | **10 of 10 (100%)** ✓ | 10 of 10 ✓ |
| Laptop speed | real time | **17 min for 20 min of video** ✓ (one clip took 327 s for 300 s) | |

Memory peaked at 0.32 GB. By the plan's rule, all 4 clips count, so the
official result is **4 of 5 bars met**.

## What went wrong with the first count

The owner first counted the clips on a counting page built for this test.
That count matched none of the log's entries (scored 0 on every measure).
The cause was a bug in the page, not the owner: the red line was drawn
squashed towards the top of the picture (the drawing area kept its default
150-pixel height), so on the second, third and fourth clips it lay across
parked cars and houses instead of the road. The owner, unsure what to count,
counted vehicles near that wrong line. The page has since been fixed and
checked. The first score stays in the record here.

## How the reference was made instead

At the owner's request, the builder counted the 4 clips. Method: still
pictures of the gate area at every moment with motion near the line (found
by plain frame differences, without the detector or tracker), judged by eye:
32 moments for 4 clips, of which 11 were vehicles crossing the line.

**Limits of this reference:**
- The builder had already seen the log's entries for these clips, so the
  count can be biased towards agreeing with the log.
- Times are read from stills, about ±1 s.
- On the moving-camera clip, "crossing the line" is ambiguous; only a
  vehicle seen crossing the drawn line while the view was steady was counted.

An independent count by someone who has not seen the log remains the
stronger test, and is the first thing to repeat before any claim beyond this
laptop.

## What this means

- For a **fixed camera** watching a road, the gate log did its job on every
  crossing in the test.
- **Moving (pan-tilt) cameras break it**: the line is drawn on the screen,
  so when the view moves, the line no longer marks the same place. A real
  product needs to detect camera movement and pause the log, or refuse such
  cameras.
- The biggest single fix found in this phase was in tracking, not detection:
  passing cars were being dropped by the tracker's motion check.
