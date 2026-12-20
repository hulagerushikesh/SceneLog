# SceneLog

SceneLog turns fixed-camera video into a plain-language timeline of events,
such as "14:02, a white van stopped at the gate". It runs on an 8 GB MacBook
Air M2 with no GPU and no paid services.

**Status:** week 1 of 3 (started 20 Dec 2026). Nothing runs yet.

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

## Documents

- [The three-week plan](planning/PLAN.md)
- [Dataset terms](docs/DATA_TERMS.md): MEVA, CC BY 4.0
- [How cameras and clips are chosen](docs/DATA_SELECTION.md)
- [How the vision-language model is chosen](docs/MODEL_CHOICE.md)
- [Downloads waiting for approval](docs/DOWNLOADS.md)

## Data credit

Uses the "Multiview Extended Video with Activities" (MEVA) dataset by Kitware
Inc. and the Intelligence Advanced Research Projects Activity (IARPA), licensed
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No video is
stored in this repository. Faces are blurred in anything published.
