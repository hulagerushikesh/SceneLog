# SceneLog: can a small on-device vision model cut false camera alerts?

**Short answer: not in this set-up.** On one hour of unseen test video, the
model check kept about half of the real alerts and removed about half of the
false ones, so it missed the pass line written down before the test.

## What SceneLog does

SceneLog turns fixed-camera video into a plain-language event timeline
("15:12, a vehicle stopped"), entirely on an 8 GB MacBook Air M2, with no GPU
and no paid or cloud services.

1. **Detect and track** people and vehicles (YOLOX-S + VisionTrack, 5 frames
   per second).
2. **Track rules** raise candidate alerts: a vehicle stops or starts, a
   person gets into or out of a vehicle.
3. **A small vision-language model** (Qwen3-VL 2B, 4-bit, via llama.cpp)
   looks at five cropped frames around each alert, describes them, and says
   YES or NO.
4. **A searchable timeline page** shows each alert with a blurred-face
   thumbnail, time, camera and sentence.

## How it was tested

- **Data:** the MEVA dataset (Kitware and IARPA, CC BY 4.0). Cameras were
  split into development and test groups, so the test cameras were never
  seen while building.
- **Choices made on development clips only:** the detector, the language
  model (three candidates, picked by rules fixed in advance), the track-rule
  thresholds, and how to ask the model (four ways compared).
- **Frozen before the test video was opened:** the clips, the matching rule,
  and the pass line: the check must keep at least 80% of the real alerts the
  rules found and remove at least 50% of the false ones.
- **Run once** on 12 test clips (3 cameras, 1 hour, 144 labelled events).

## Result

| | Alerts | Real | Precision | Real alerts kept | False alerts removed |
|---|---|---|---|---|---|
| Track rules alone | 89 | 32 | 0.36 | — | — |
| Rules + model check | 47 | 17 | 0.36 | 17 of 32 (53%) | 27 of 57 (47%) |

The check failed both conditions. On development clips, changing how the
model was asked moved the balance between the two kinds of mistake but never
made it better at telling them apart, and the test confirmed that.

**Laptop cost for one hour of video:** about 47 minutes of detection and
tracking at 0.4 GB of memory, then 5 minutes of model checks at 2.2 GB.

## What it does not show

Three cameras, one hour, four event types, one 2-billion-parameter model.
It does not show that larger or video-trained models would fail, or that
the approach fails on other kinds of cameras. The track rules found only 22%
of the labelled events, mostly because small, far-away people are missed,
and the model check cannot recover events that were never raised.

## Privacy

The people in MEVA did not consent to their images being republished, so
every published thumbnail and demo frame has people's heads blurred, using
both the saved tracks and a fresh person search on each frame.

Full details: [test protocol](TEST_PROTOCOL.md), [test result](WEEK2_TEST_RESULT.md),
[dev comparisons](WEEK2_DEV_VARIANTS.md), [model choice](MODEL_CHOICE_RESULT.md).
