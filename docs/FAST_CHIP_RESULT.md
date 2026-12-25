# Is the faster chip safe to use? (gate 1, 2026-12-23)

R1 in [the two-week plan](../planning/TWO_WEEK_PLAN.md). The rule was fixed
before the run: same answers and no overheating, or stay with the main
processor.

## Verdict: yes, SceneLog now uses the laptop's graphics chip

| Check | Result |
|---|---|
| 40 minutes of work without a pause | done: 49 clips, 4.1 hours of video |
| Heat | **no warning** at any point |
| Slowing down as it warms up | **none seen**: about 46 seconds per 5-minute clip at the end, 53 at the start |
| Memory | 0.37 GB at most |
| Same detections as before (52 clips compared) | **1,057,389 of 1,057,389** matched, with the same confidence |
| Every past test replayed on the new detections | **456 of 456 recorded answers the same**, all scores the same |

Seven of the 1,057,389 boxes sit more than half a pixel from where they were
(1.2 pixels at most). No answer changed because of them.

## A whole video through the app

A 35-minute phone-style video was added in the app: bay drawn, read, diary
written.

| | Main processor (earlier) | Graphics chip (now) |
|---|---|---|
| Reading and writing the diary | about 27 minutes | **6.2 minutes** |
| Visits in the diary | 10 | the same 10, same times |

At this speed an hour would take **about 11 minutes**. That is worked out from
35 minutes, not timed on a full hour. The bar is 25 minutes.

*Timed on 25 December: a full hour took **16 minutes**
([result](CLEAN_START_RESULT.md)).*

## Found on the way

"Parked over 30 minutes" missed vehicles that were hidden for a while, because
each piece of the stay was timed alone. It now times the whole visit. On this
video, 1 vehicle had raised the alert; 8 should have. The tested gate alerts
are not affected.

## Limits

- One laptop, one evening, on a desk. A hot room or a closed cupboard is not
  tested.
- Other programs ran at the same time, so the times are rough.
- The phone-style video was made from public clips. It is not a real phone
  recording.
