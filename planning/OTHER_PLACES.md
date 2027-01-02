# Does SceneLog work in a place it has never seen?

**Plan, 2 January 2027. Nothing downloaded; it waits for the owner's yes.** This is the largest hole in
the foundation: everything so far was measured on one American training site, in daylight, in March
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
3. Areas are drawn on one still of each scene. Rules, areas and bars are saved before anything is scored.
4. **The bars of 8 January:** 80% found, 90% right. The same frozen SceneLog, so the two answers
   can be laid side by side. It runs once, after 8 January.
5. The [comparison with plain alerts](PLAIN_ALERTS.md) runs on it as well, so that the empty-spot check is
   tried where it was not made.

**Known weak points.** Half the clips are shorter than about 76 seconds, so "how long it stayed" can hardly
be tested, and a stop near the start may be lost. The label files carry no licence of their own
that was found. Light and weather are not known yet.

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
