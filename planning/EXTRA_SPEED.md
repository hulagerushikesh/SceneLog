# What should the extra speed buy? (R2, rule fixed 2026-12-24, before any run)

**Result:** no way passed, so today's way stays
([numbers](../docs/EXTRA_SPEED_RESULT.md)). The rule below is unchanged.

The faster chip leaves room to look harder at each video. The gap is known:
people under 60 pixels tall are found only 1 time in 7
([by size](../docs/MISSED_BY_SIZE.md)). Vehicles are already found well, so
**nothing here changes how vehicles are found.**

## What is compared

All on the old tuning clips (3 cameras), in one pass over the video: the 2.5
minutes of each clip with the most labelled people. One of the 12 clips has no
labelled people and is left out.

| Name | What it does | Extra looks |
|---|---|---|
| **Today** | the whole picture, 5 times a second | none |
| **Two halves** | today, plus the left and right half enlarged | 2 per picture |
| **Closer look** | today, plus one enlarged square around the place the owner drew | 1 per picture |
| **More pictures** | the whole picture, 10 times a second | 1 per picture |

One place per camera was drawn on a still before any run, where an owner
might draw one: the far crossing (G424), the shelter and road (G328), the far
car park (G340).

## What is measured

- **Followed:** once a second, the share of labelled people who have a
  person's track on them (overlap 30% or more). A track is what the diary
  uses, so this counts more than a single detection.
- **In the place:** the same, only for people standing in the drawn place.
  This is the fair comparison for "closer look".
- **In one piece:** of the time a labelled person is followed, how much is on
  one track. Losing and restarting a person makes false entries.
- **Real or not:** MEVA does not label everyone, so extra tracks may be real
  people. 60 extra tracks per way, picked at random, are looked at by eye.
- **Time and memory** for one hour of video.

Each camera counts the same, so one crowded clip cannot decide it.

## The rule

A way is **clearly better** only if all of these hold:

1. People under 60 pixels tall in the drawn place: followed at least **15
   points** more often than today, and no camera more than 2 points worse.
2. At least **80%** of the extra tracks looked at are real people.
3. "In one piece" is not more than 5 points worse than today.
4. One hour of video still takes **25 minutes or less**, with memory under 4 GB.

If more than one passes, the one that follows most people in the place wins;
within 5 points of each other, the cheaper one wins. If none passes, today's
way stays and the speed is kept for shorter waits. A newer detector is
compared on 28 December, if the owner approves the download, by the same rule.

**It is then used only for places that watch people.** Gates and bays that
watch only vehicles stay exactly as they are, checked by the safety net.

## What this cannot show

This video has been used before, so it only picks a way. It does not prove
that people counting or school pickup works. That needs the new clips.
