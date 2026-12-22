# Second job: how long each vehicle stayed (the warehouse step)

**Started 2026-12-22 at the owner's go-ahead ("yes start it"). Status: plan
and target numbers written before any pairing code was run on real video.
Tested once on 2026-12-22: not enough evidence (only 2 true pairs), and the
matching found neither of them ([test result](../docs/STAY_TEST_RESULT.md)).
The gate log got all 27 crossings of the test half-hour right.**
The numbers below are fixed now, the same way as the gate log and the
research test.

## The job, in one line

The gate log already says when a vehicle went **in** and when one went
**out**. This step matches each In with the Out of the **same vehicle**, so
the log can say:

| Vehicle | Arrived | Left | Stayed |
|---|---|---|---|
| white pickup | 15:31:10 | 15:44:02 | 12 min 52 s |
| dark SUV | 15:36:40 | (still inside when the video ends) | |
| grey car | (already inside when the video starts) | 15:33:05 | |

This is what a warehouse yard, a loading bay or a society gate wants: how
long each truck or visitor stayed, and who is still inside.

## How it works (plain words)

- For every crossing, take a few pictures of the vehicle as it crosses.
- Describe each vehicle by its colours and its size where it crosses the
  line (the line is in the same place every time, so size can be compared).
- For each Out, look back at the earlier Ins and pick the one that looks
  most like it. Only accept the match when it is **clearly better than the
  next best** one. A wrong "stayed 45 minutes" is worse than "not sure", so
  when two vehicles look alike, both are left unmatched.
- Unmatched Ins are listed as "still inside when the video ends"; unmatched
  Outs as "already inside when the video starts". Nothing is made up.

No new models and nothing to install: this reuses the vehicle boxes the gate
log already finds.

## Data

The gate camera G336 (school site) on 2018-03-15 has two unbroken half-hours
of video in MEVA: **14:50–15:20** and **15:30–16:00** (6 clips each, the
gap between them is missing from MEVA). Three of these clips are already on
the laptop; the other **9 clips (2.14 GB, public MEVA bucket, CC BY 4.0,
₹0)** need the owner's download approval first.

- **Build and tune on:** 14:50–15:20.
- **Test on:** 15:30–16:00, run once with settings frozen.
- Stays longer than the half-hour cannot be seen; those vehicles show up as
  "still inside" or "already inside", and that is counted as right.

The gate line is the one already drawn for G336 in
[selection/gates.json](../selection/gates.json); it is not changed.

## Who makes the reference

The builder (Claude), at the owner's request (the owner asked Claude to do
the counting itself). It is made **before** the pairing is run on the test
half-hour: first every crossing is counted from stills, as for the gate
test, then for each In the builder decides from pictures which Out (if any)
is the same vehicle. This is not independent of the builder, and the result
will say so.

## What "useful" means (fixed now)

On the test half-hour, compared with the builder's reference. "True pairs"
are vehicles the reference sees both going in and coming out.

| Measure | Must reach |
|---|---|
| True pairs that SceneLog matches correctly (of those whose In and Out are both in the gate log) | at least **80%** |
| Matches SceneLog makes that are correct | at least **90%** |
| Time stayed within 10 s of the reference, for correct matches | at least **95%** |
| Laptop: matching adds at most 10% to the gate log's run time, under 4 GB memory | yes |

Also reported, but not a bar: true pairs matched correctly end to end
(including pairs the gate log itself missed).

**Too little evidence rule:** if the reference has fewer than **5 true
pairs** in the test half-hour, the result is "not enough evidence", not a
pass, and more video is needed before saying it works.

## Steps

1. Write this plan and the numbers (done).
2. Build the matching on top of the gate log, with tests.
3. Owner approves the 9-clip download (2.14 GB, ₹0).
4. Run the gate log on all 12 clips (detection is about real time, so two
   runs of at most 40 minutes with a rest between).
5. Tune on 14:50–15:20 only.
6. Make the reference for 15:30–16:00, then run the matching once and score
   it.
