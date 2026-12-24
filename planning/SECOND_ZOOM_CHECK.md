# The second zoom check (R2, rule fixed 2026-12-24, before the run)

*Done: [the result](../docs/SECOND_ZOOM_RESULT.md) is "not enough evidence", so
the closer look stays off. Nothing below was changed after the run.*

The [first check](../docs/EXTRA_SPEED_RESULT.md) found that a closer look at
the drawn place follows far more small people, but it failed its rule. One
condition of that rule was not fair, because it compared different people.
This is one more try, with a corrected rule, on video the first check did not
use. **It is run once. If it fails, the closer look stays off** until there is
new video or a better detector.

## What is compared

Only **today** against the **closer look** (today plus one enlarged square
around the drawn place). The other two ways are dropped: two halves cost more
and found fewer people, and more pictures found almost nobody extra.

The video is the same 11 tuning clips, but **the part the first check skipped**:
everything outside the busiest 2.5 minutes of each. Pieces shorter than 20
seconds are left out. The drawn places, the settings and the labels do not
change.

## The rule

The closer look passes only if all five hold:

1. **More people.** People under 60 pixels tall in the drawn place are followed
   at least 15 points more often than today, and no camera is more than 2
   points worse. Each camera counts the same.
2. **Real people.** At least 80% of 60 extra tracks, picked at random and
   looked at by eye, are real people.
3. **No harm to what works (corrected).** Over the seconds in which *both* ways
   follow the same person, "in one piece" is not more than 5 points worse.
4. **Not written down again and again (new).** Small people followed in the
   drawn place get at most **1.6 tracks each**. A track counts when it is on
   the person for 2 seconds or more.
5. **Time.** One hour of video takes 25 minutes or less, under 4 GB of memory.

If fewer than 20 small people are followed in the drawn places, the answer is
"not enough evidence", whatever the numbers say.

**Where 1.6 comes from.** It is what today's way does now for people it sees
well (60 pixels and taller): 29 tracks for 18 people on the first half. So the
condition asks for the same quality on small people, not for perfection.

**How time is measured.** Another project is using this laptop heavily, and it
is not ours to stop. So both ways read the same short pieces in turn, and the
ratio between them is applied to the time already measured on a quieter laptop
(about 11 minutes for an hour). That makes it an estimate.

## Said before the run

On the first half, the closer look gave about **2.2 tracks for each small
person**, so condition 4 is likely to fail. Joining broken tracks afterwards
was tried on the first half and helped by only a few points, so it is not used
here. The run is still worth its few minutes: it shows whether the gain in
people followed holds on other minutes, and the newer detector will be judged
by this same rule.

## What it cannot show

The clips are old and the cameras are the same three. A pass would allow the
closer look to be offered as a choice for places that watch people. It would
not prove that people counting or school pickup works.
