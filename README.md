# SceneLog

SceneLog turns fixed-camera video into a plain-language timeline of events,
such as "14:02, a white van stopped at the gate". It runs on an 8 GB MacBook
Air M2 with no GPU and no paid services.

**The app (in progress, [two-week plan](planning/TWO_WEEK_PLAN.md)).** An
ordinary Mac app with its own window and everything it needs inside, for Macs with an Apple chip
([how to start](docs/START.md)). Choose a video, mark a loading bay or a gate on its picture, and SceneLog reads the video by itself, with pause and carry on. You
get a diary you can search by time, a clip behind every line, "fix this" for
wrong lines (SceneLog's own version is kept beside yours), alerts, and a
one-page daily report with a spreadsheet. Everyone signs in with their own
name, what each person opens is listed, and old video is deleted after the
days you choose ([privacy and access](docs/PRIVACY.md)). It opens only on your
own computer; nothing is uploaded, and heads are blurred wherever a person is
found.

**Phase 2: the first real job, the vehicle gate log.** A line is drawn once
across a gate; SceneLog writes down each vehicle going in or out, with the
time, and pauses (saying so) when the camera turns away. On a fresh blind
test (30 minutes of new video, 2 cameras) it logged **13 of 13 crossings** in
the right direction within 3 seconds, with no false entries, faster than real
time. The test is small and daylight only, and the count was made by the
builder before the log ran, not by an independent person. See
[the plan](planning/GATE_LOG.md), [the fresh test](docs/GATE_FRESH_TEST.md)
and [how each real-world use case is approached](planning/REAL_WORLD.md).

```bash
.venv/bin/python -I scripts/gate_side.py fresh --videos VIDEO_DIR \
    --detector yolox_s.onnx --dets runs/gate_dets --out runs/gate_fresh
```

**Phase 1 (done):** [Project summary](docs/PROJECT_PAGE.md). The pipeline runs end to end on 1 hour of MEVA dev
video; detector (YOLOX-S), model (Qwen3-VL 2B) and the way the model is asked
are chosen on dev by rules fixed in advance. The
[test protocol](docs/TEST_PROTOCOL.md) was frozen with the owner's yes and run
once: **the test result is a fail** — the model check kept 53% of real alerts
(needed 80%) and removed 47% of false ones (needed 50%). See
[the test result](docs/WEEK2_TEST_RESULT.md).

## The research question

Does a small on-device vision-language check cut false event alerts, compared
with track rules alone, without losing more than a small, fixed share of real
events? The rules, the dev/test split and the pass line are written down before
the test video is opened. A "no" is reported the same way as a "yes".

## How it works

1. A small detector finds people and vehicles; [VisionTrack](https://pypi.org/project/visiontrack-mot/)
   (`visiontrack-mot` 0.6.0) follows each one over time.
2. Simple rules on the tracks suggest candidate events: a vehicle stops or
   starts, a person gets into or out of a vehicle.
3. For each candidate only, a small vision-language model looks at a few frames,
   confirms or rejects it, and writes one line.
4. A local web page lists the events with a thumbnail, a time and a sentence.

## Running the research scripts

The app does not need this section. Set-up (once): a Python environment just for SceneLog, and llama.cpp from
Homebrew for the vision-language model.

```bash
$HOME/miniforge3/bin/python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
brew install llama.cpp
.venv/bin/python -m pytest
```

One clip, track rules only, then with the model check:

```bash
.venv/bin/python -I scripts/run_clip.py CLIP.avi --detector models/detector/yolox_s.onnx --out runs/clip1
.venv/bin/python -I scripts/run_clip.py CLIP.avi --detector models/detector/yolox_s.onnx --out runs/clip1 \
    --vlm-model MODEL.gguf --vlm-mmproj MMPROJ.gguf
```

The searchable timeline page and the 60-second demo (people's heads blurred
in both) are built from a checked run:

```bash
.venv/bin/python -I scripts/build_timeline.py test --runs runs/test_full --tracks runs/test_rules \
    --videos VIDEO_DIR --labels LABEL_DIR BOX_DIR --detector yolox_s.onnx --out outputs/timeline
.venv/bin/python -I scripts/make_demo.py --runs runs/test_full --tracks runs/test_rules \
    --videos VIDEO_DIR --labels LABEL_DIR BOX_DIR --detector yolox_s.onnx \
    --result runs/test_pass_line.json --out outputs/demo/scenelog_demo.mp4
```

Each run writes `events.json` and a readable `events.md`. Scripts that read
downloaded video or labels run with `-I` (isolated mode).

## Documents

- [The three-week plan](planning/PLAN.md)
- [Dataset terms](docs/DATA_TERMS.md): MEVA, CC BY 4.0
- [How cameras and clips are chosen](docs/DATA_SELECTION.md)
- [How the vision-language model is chosen](docs/MODEL_CHOICE.md) and
  [what was chosen](docs/MODEL_CHOICE_RESULT.md)
- [Track-rule tuning on dev](docs/RULES_TUNING.md)
- [Week-1 dev result](docs/WEEK1_DEV_RESULT.md)
- [Four ways of asking the model, compared on dev](docs/WEEK2_DEV_VARIANTS.md)
- [Week-2 test protocol](docs/TEST_PROTOCOL.md) (frozen 2026-12-21)
- [Arrival and leaving test](docs/ARRIVAL_TEST_RESULT.md): a miss, and why
- [SceneLog beside plain camera alerts](docs/PLAIN_ALERTS_RESULT.md): practice on used video; less watching than movement alerts, and which part of SceneLog earns it
- [Alerts that learn from clicks](docs/ALERT_LEARNING_RESULT.md): bars met, but not thanks to the clicks
- [Week-2 test result](docs/WEEK2_TEST_RESULT.md) and the [owner's description check](docs/DESCRIPTION_CHECK.md)
- [Project summary](docs/PROJECT_PAGE.md) and [what must be true before it goes public](docs/PUBLISHING.md)
- [Downloads and approvals](docs/DOWNLOADS.md)

## Data credit

Uses the "Multiview Extended Video with Activities" (MEVA) dataset by Kitware
Inc. and the Intelligence Advanced Research Projects Activity (IARPA), licensed
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No video is
stored in this repository. Faces are blurred in anything published.

## Licence

The code is released under the [MIT licence](LICENSE). The MEVA video and
labels are not part of this repository and keep their own CC BY 4.0 licence;
the models used (YOLOX, Qwen3-VL) are Apache-2.0 and are downloaded separately.
