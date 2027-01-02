# Does SceneLog work in a place it has never seen?

**Plan and rules, 2 January 2027.** The owner accepted the agreement and approved the download the same
day. This is the largest hole in the foundation: everything so far was measured on one American training site, in daylight, in March
2018. Of the 13 clips of 8 January only the two of G506 come from a camera that is new to stops.

## What was looked for

Free video from fixed cameras, in another place, with stops and departures marked by somebody else,
that may be used for this.

| Collection | May it be used? | Stops marked? | Judgement |
|---|---|---|---|
| **VIRAT Ground** (car parks and roads at several American sites) | Yes, research and commercial, after accepting [its agreement](https://data.kitware.com/api/v1/collection/56f56db28d777f753209ba9f). Clips may not be passed on | **Yes, with the same names as now** | **First choice** |
| [Riga](https://www.mdpi.com/2306-5729/7/4/40) (Latvia, 50 cameras, night and rain) | CC BY 4.0, says its paper; not checked at the source | No, only crossings of a line | Later, for night and rain; Claude would have to count |
| [AAU RainSnow](https://www.kaggle.com/datasets/aalborguniversity/aau-rainsnow) (Denmark) | CC BY 4.0 | No | Later |
| CityFlow, MIO-TCD, TSBOW | Not commercially | No | Left out |
| Street Scene, UA-DETRAC | No licence found | No | Left out |

**No free collection was found with marked stops at night, in rain, or outside America.** So passing
would mean "other sites too", not "anywhere". A real camera is still needed for that.

## The test

1. **34 clips, 62 minutes, 6.26 GB,** from four scenes (0002, 0400, 0401, 0500): every clip of the
   collection's "validate" part for which both video and labels were found. No choosing by hand.
2. **Labels first.** The due moments are counted before a video is fetched. Fewer than 40: no videos.
3. Areas are drawn on the first still of each recording. Rules, areas and bars are saved before anything is scored.
4. **The bars of 8 January:** 80% found, 90% right. The same frozen SceneLog, so the two answers
   can be laid side by side. It runs once, after 8 January.
5. The [comparison with plain alerts](PLAIN_ALERTS.md) runs on it as well, so that the empty-spot check is
   tried where it was not made.

## The rules, fixed before any video is read by SceneLog

- **Marks.** VIRAT's `vehicle_stopping` and `vehicle_starting` are taken as MEVA's stop and start; building
  vehicles count as vehicles.
- **Due means it stood.** In VIRAT many "stops" are cars that only slow down and drive on. A mark is
  asked for only when its own hand-drawn boxes stay in one place, within a quarter of their size, for
  5 seconds. Others are treated as pauses: they need not be in the diary, and a line for one is right.
- **Areas.** Drawn on the first picture of each recording, without looking at the marks: everything in
  front of the line where an ordinary car is 40 dots tall in a picture 1,080 dots high, so 27
  in one of 720. What is farther away is left out, as on 8 January. An area is not redrawn later.
- **Clip edges.** SceneLog looks 8 seconds before and after a stand. These clips are cut by others, often in the
  middle of something, so marks and lines within 8 seconds of a clip's start or end are left out
  of the verdict.
- **Otherwise as on 8 January:** same kind, within 2 seconds of the marked span, boxes overlapping,
  each mark used once. Every other line without a mark counts against SceneLog.
- **Reading and diary** are the app's own, at the commit tested on 8 January. If stops are changed after
  that test, this one still runs on the frozen commit first; a later version is a second, separate number.
- **Verdict:** "met the bars here", "miss", or "not enough evidence" under 40 due moments. Never "works
  anywhere". If fewer than three of the four scenes hold 5 due moments, that is said beside it. One run.
  Only a crash may be fixed, and the fix is written down.
- **Always beside it:** the same score by the 8 January rule with nothing left out, each scene alone, and the 95%
  range when whole recordings are drawn again, since clips of one recording resemble each other.

These rules were corrected on 2 January, before any of the videos was read by SceneLog. The professor
found that by the 8 January rule a miss was nearly certain: of 119 due marks, tall enough, only 83
really stand for 5 seconds. Whether the same holds for the clips of 8 January cannot be checked from their
labels, since those boxes end with the mark; that test keeps its rules.

## What is there, counted before SceneLog reads anything

All 34 videos arrived on 2 January: 61.8 minutes, 12 recordings, by day. Only the first picture of each
recording was looked at. The camera stands still from one recording to the next, so each scene has one
area (`selection/scenes/virat_*.json`).

| Scene | What it shows | Due | Left out near a clip's edge | Too far away | Pauses |
|---|---|---|---|---|---|
| 0002 | a large car park, far and filling up | 21 | 4 | 14 | 141 |
| 0400 | a campus road and the corner of a car park | 22 | 1 | 6 | 26 |
| 0401 | a small car park, close | 18 | 1 | 0 | 17 |
| 0500 | a city street with road works and a row of parked cars | 12 | 5 | 0 | 13 |
| **All** | | **73** | 11 | 20 | 197 |

73 are due, 40 were needed, and all four scenes hold more than 5. To meet the bar, 59 of 73 must be found.
By the 8 January rule 121 would be due.

**Known weak points.** 0400 and 0401 look like two views of the same grounds, so these are three places rather than
four. Half the clips are shorter than about 76 seconds, so "how long it stayed" can hardly be tested.
All of it is daylight and dry. The label files carry no licence of their own that was found. The comparison
with plain alerts still has to be taught these clips' lengths; its rules stay as they are.

**Kept out:** no VIRAT clip or picture goes into SceneLog, its download, its example, the demo or this
repository. Kitware can end the agreement at any time; then the files are deleted.

## What others report

None of it can be laid beside "found" and "right" as counted here; they use other measures and
far larger computers.

- In NIST's public contest on VIRAT the best score on [six vehicle activities](https://arxiv.org/pdf/2203.03796) was
  0.295 (an averaged share missed; lower is better).
- Three paid systems on Florida roads: [33%, 48% and 68%](https://www.mdpi.com/1424-8220/26/20/6451) of the
  stopped-vehicle alerts were false. What they missed was not counted.
- No independent figure was found for how often plain motion alerts at a home or shop are useless.
  The often quoted ones are advertising.
