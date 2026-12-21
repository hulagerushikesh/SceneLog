# Week-2 test protocol

**Status: frozen. Written 2026-12-21 before any test video was downloaded,
and approved by the owner the same day. It is not changed after this.**

## The question

> Does a small on-device vision-language check cut false event alerts,
> compared with track rules alone, without losing more than a small, fixed
> share of real events?

## Pass line

On the test clips, compared with the track rules alone, the model check must:

1. **keep at least 80% of the real alerts** the rules found (lose at most
   20%), **and**
2. **remove at least 50% of the false alerts** the rules raised.

Both must hold. Either failing is a **fail**, and a fail is reported the same
way as a pass. The verdict uses the plain counts. 95% ranges are shown next
to them because the counts will be small (a few dozen real alerts), and the
write-up will say when a range crosses the line.

An alert is **real** when it matches a human label: same event type, time
inside the labelled span ±2 s, and for vehicle events, boxes overlapping
(as in week 1). Each rules alert is marked real or false once, from the
rules-alone match, and keeps that mark when the model check is scored. An
alert is **removed** only when the model gives a clear NO; a reply with no
clear YES or NO keeps it.

**What dev predicts:** on dev, the chosen set-up kept 58% of real alerts and
removed 52% of false ones, so it would fail the first condition. The line is
not moved to fit that; it was proposed before the variants were run.

## What runs (everything fixed on dev)

| Part | Setting |
|---|---|
| Test clips | the 12 in `selection/clips.json` (cameras G336, G436, G339; 1 hour; 144 labelled events), chosen by the rule fixed on 2026-12-20 |
| Detector | YOLOX-S, 640 input, confidence cut-off 0.3, 5 frames per second |
| Tracker | VisionTrack 0.6.0, default settings, people and vehicles kept apart |
| Track rules | the dev-tuned settings in `docs/RULES_TUNING.md` |
| Model | Qwen3-VL 2B (Q4_K_M), same server settings as week 1 |
| How it is asked | Variant D from `docs/WEEK2_DEV_VARIANTS.md`: five frames at −4, −2, 0, +2, +4 s, description first, YES/NO on a bare last line, reply limit 90 tokens |

## How the test is run

1. Download the 12 test clips and their box files (separate owner approval).
2. Detection and tracking, in runs of at most 40 minutes with a 5-minute
   rest in between, one heavy job at a time.
3. Track rules, then the model check on every rules alert.
4. Score once with the matching above; write the result whether it passes
   or fails.

**Run once.** No setting, prompt, threshold or clip changes after the first
test video is opened. If something crashes, only the crash is fixed, the
fix is written down, and the run continues from the saved work. If camera
G339 turns out to move (a known risk recorded before the test), it stays in
and is reported.

## Also reported (not part of pass or fail)

- Rules-alone and checked precision and recall against all labels, by
  event type.
- Laptop cost: minutes per hour of video and peak memory, per stage.
- **Description check:** 30 checked alerts drawn at random (seed 20261228)
  from those the model kept. The owner looks at each against the video and
  answers three yes/no questions: is the vehicle type right, is the colour
  right, is what happened right. The share of "yes" for each is reported.
  Faces are blurred in any still shown outside the laptop.

## What this test cannot show

It covers three cameras, one hour, and four event types from one dataset.
A pass would mean the check helps on this kind of fixed outdoor camera with
these rules, not that it works everywhere. Rules recall stays low (about 17%
on dev) because the detector misses far-away people, and the model check
cannot recover events the rules never raised.
