# Week 2, step 1: four ways to ask the model, compared on dev only

**Written 2026-12-21, before any of the new variants was run.** The choice
rule below is fixed now and is applied mechanically to the dev answers.
Test video is not downloaded or opened at this step.

## Why

On dev in week 1 the model check removed 49 of 54 false alerts but also
dropped 13 of the 19 real events the rules had found. Some replies said "NO"
on the first line and then described the event happening. Two changes are
tried, alone and together. Nothing else changes: same model (Qwen3-VL 2B,
same file), same server settings, same crops (half-box margin, at most 448
pixels), same four questions word for word, same 73 dev candidates.

## The four variants

| Variant | Frames | Order of the answer |
|---|---|---|
| A. Week-1 prompt | 3, at −2, 0, +2 s | YES/NO first, then a description |
| B. Describe first | 3, at −2, 0, +2 s | description first, YES/NO on the last line |
| C. Five frames | 5, at −4, −2, 0, +2, +4 s | YES/NO first, then a description |
| D. Both | 5, at −4, −2, 0, +2, +4 s | description first, YES/NO on the last line |

Prompts, word for word (`{question}` is the frozen question for the event type):

- **A:** "These are 3 frames from a fixed outdoor camera, 2 seconds apart, in
  time order. {question} Answer on the first line with only YES or NO. On the
  second line, describe the vehicle (type and colour) and what happened, in
  at most 15 words."
- **C:** as A, with "3 frames" replaced by "5 frames".
- **B:** "These are 3 frames from a fixed outdoor camera, 2 seconds apart, in
  time order. First, in at most 25 words, describe the vehicle (type and
  colour) and what the vehicle and any people do across the frames. Then
  answer this question on a new last line with only YES or NO: {question}"
- **D:** as B, with "3 frames" replaced by "5 frames".

Reply length limit: 60 tokens for A and C (as in week 1), 90 for B and D,
because their description comes before the answer.

**Reading the verdict.** A and C: the first line, as in week 1. B and D: the
last line that is only YES or NO (an "Answer:" label and punctuation are
allowed), so a description line such as "No person is near the car" is never
read as a NO. (This wording was tightened while writing the code, before any
variant was run.) **An alert is removed only on a clear
NO**; a reply with no clear YES or NO keeps the alert. (In week 1 every reply
had a clear YES or NO, so this does not change the week-1 numbers.)

## How the variant is chosen

On the 73 dev candidates (19 real, 54 false, using the same matching as
week 1):

- **Real kept** = real alerts kept ÷ 19. **False removed** = false alerts
  removed ÷ 54.
- **Gates** (as in the week-1 model choice): median ≤ 8 s per question,
  slowest ≤ 30 s, server peak memory ≤ 3.0 GB. A variant failing a gate is
  out.
- **Rule:** among variants with **real kept ≥ 80%**, pick the one with the
  most false removed. If none reaches 80%, pick the one with the most real
  kept. Either way, a difference of 2 alerts or fewer counts as a tie, and a
  tie goes to the simpler variant in the order A, B, C, D.

The 80% matches the proposed week-2 pass line (lose at most 20% of real
events). If the owner sets a different line, the same rule is re-applied to
the saved dev answers with the new number; nothing is rerun.

## Honest limits

19 real alerts is a small number: one alert is about 5 points of "real
kept". The dev clips were also used to tune the rules. So this step only
picks how to ask; the test answers whether it works.

## Result (2026-12-21)

All four ran on the same 73 dev candidates, one model server at a time.

| Variant | Real kept (of 19) | False removed (of 54) | No clear answer | Median / slowest s | Peak memory |
|---|---|---|---|---|---|
| A. Week-1 prompt | 5 (26%) | 48 (89%) | 0 | 1.1 / 2.1 | 2.10 GB |
| B. Describe first | 6 (32%) | 27 (50%) | 4 | 2.6 / 23.7 | 2.10 GB |
| C. Five frames | 5 (26%) | 46 (85%) | 0 | 2.1 / 4.3 | 2.11 GB |
| **D. Both** | **11 (58%)** | **28 (52%)** | 3 | 2.5 / 6.4 | 2.21 GB |

All four pass the speed and memory gates. None reaches 80% real kept, so the
rule picks the one that keeps the most real alerts: **D, describe first with
five frames.** It is used unchanged in the test.

By event type, D kept 2 of 5 real stops, 4 of 9 real starts, 4 of 4 real
"gets in" and 1 of 1 "gets out", and removed 6 of 11, 9 of 10, 6 of 17 and
7 of 16 false ones.

**What to take from it:**

- Each change alone did little for real events; together they doubled the
  real alerts kept (5 → 11), at the cost of removing far fewer false ones
  (48 → 28). The model trades one error for the other; it does not get
  clearly better at telling them apart.
- **On dev, even the best variant misses the proposed 80% line.** If the test
  behaves like dev, the week-2 result will be a fail. That is still a valid
  result and will be reported as one.
- The 3 replies with no clear answer under D ran out of reply length while
  still describing; under the fixed rule they keep their alert. Raising the
  length limit would be a change after seeing dev results, so it is left as
  is and noted.
- Variant A keeps 5 real alerts here where week 1 reported 6. Week 1
  re-matched the kept alerts to the labels on their own, which can pair a
  kept alert with a label another alert had taken. Here each alert is marked
  real or false once, from the rules-alone match, and keeps that mark. The
  test uses this second way.
- A first attempt at B, C and D ran by mistake with the week-1 prompt (the
  variant switch was not passed). Those answers were thrown away and all
  three were rerun correctly; variant A's run is the week-1 prompt as intended.
