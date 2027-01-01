# Loading-bay log: test result (2026-12-22)

Plan and target numbers: [planning/LOADING_BAY.md](../planning/LOADING_BAY.md).
Camera G424 (a school parking lot standing in for a warehouse bay), test video
2018-03-11 11:15–12:00, run once with settings frozen on 2018-03-13 15:50–16:35.

## Verdict: not enough evidence

The test video holds only **2 complete visits** (seen arriving and leaving).
The plan fixed, before anything ran, that fewer than 6 means "not enough
evidence", whatever SceneLog scores. This was known when the reference was made,
before SceneLog ran on the test video. SceneLog got both visits right, but two
visits cannot show the 80% / 90% targets are met.

## Numbers

| Measure | Target | Test |
|---|---|---|
| Complete visits found, arrival and departure each within 20 s | 80% | **2 of 2** (11:30:50–11:52:17 and 11:33:36–11:58:31, both to the second of the reference) |
| Logged visits that are real vehicles (none made up, none doubled) | 90% | **13 of 13** |
| Time stayed within 30 s | 90% | **2 of 2** (off by 0.2 s and 1.4 s) |
| Already-there / still-there vehicles shown that way with the right time | yes | **partly**: 4 of 13 log lines carry a wrong time (below; first counted as 5) |
| Speed and memory | not slower than the gate log, under 4 GB | **yes**: 174–280 s of work per 5-minute clip, about 0.25 GB |

The scorer's own strict count (it pairs by time only) says 9 of 13 log lines
right and 3 of 5 partial visits right. Checking each line by its position in
the picture, the builder counts **9 of 13 log lines fully right** (corrected on 1 January
2027; first counted as 8). The 4 wrong, and one that was wrongly called wrong:

1. The maroon SUV left at 11:16:40 (SceneLog had that), but a car driving past
   the same frame-edge point 90 s later was joined onto it, so the log says
   11:18:20. Cause: the rule that rejoins a parked car that drops out for a
   while also accepts a car that has already driven to the frame edge.
2. A white sedan's departure is logged 21 s late (limit 20 s): the track kept
   going a moment after the car left the picture.
3. The red pickup, parked the whole time, is logged as leaving at 11:59:19: a
   passing car hid it in the last minute and the video ended before it was seen
   again.
4. A car in the bottom-left corner, parked the whole time, is logged as arriving
   at 11:15:23: it was first detected 22 s in, past the 15 s allowance.
5. *Corrected 1 January 2027: this line was right.* It was written here that the car
   half out of the picture at the right edge was parked the whole time. The video shows a
   silver car driving in at 11:27:01, as SceneLog logged; a different car stood there at
   the start. The verdict stays: 2 complete visits are not enough evidence.

Items 3 and 4 are about vehicles cut by the frame edge or the video edge; item 1 is
a fixable rule. None of these touched the two complete visits.

## Tuning (2018-03-13, before the test)

On the tuning video SceneLog logged the one complete visit (dark minivan
15:53:41–16:23:58, about 30 min), the two early departures and the three late
arrivals. Two fixes were made there: back-to-back clips that overlap by a
fraction of a second are now joined, and a parked car that drops out and comes
back in the same spot within 10 minutes stays one visit. Settings were then
frozen and committed before the test ran.

## What this does and does not show

- It shows the bay log works end to end on a real parking lot: arrival,
  departure and time stayed for vehicles that come and go, on a laptop, faster
  than real time.
- It does **not** show the targets are met: 2 complete visits is too few, and
  the reference is the builder's own (made from stills before running, with
  MEVA's labels used only as pointers), not independent.
- A school car park on a Sunday morning is not a warehouse bay with trucks.
