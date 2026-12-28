"""Find and follow people and vehicles (stage 1 of the pipeline).

Video is decoded by ffmpeg at a low, fixed frame rate (5 per second) and
shrunk to the detector's input size on the way in, so Python only ever holds
one small frame. YOLOX finds objects; VisionTrack's ByteTracker
(``visiontrack-mot`` 0.6.0, used as an ordinary dependency) follows them.
"""
from __future__ import annotations

import os
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .events import Track

PERSON, VEHICLE = 0, 1
COCO_PERSON = {0}
COCO_VEHICLE = {2, 3, 5, 7}  # car, motorcycle, bus, truck
DETECTORS = {  # file name -> square input size of the official ONNX export
    "yolox_nano.onnx": 416,
    "yolox_tiny.onnx": 416,
    "yolox_s.onnx": 640,
}


@dataclass
class VideoInfo:
    width: int
    height: int
    fps: float
    duration_s: float


def probe(path: str) -> VideoInfo:
    import imageio_ffmpeg

    gen = imageio_ffmpeg.read_frames(path)
    try:
        meta = next(gen)
    finally:
        gen.close()
    w, h = meta["source_size"] if "source_size" in meta else meta["size"]
    return VideoInfo(int(w), int(h), float(meta["fps"]), float(meta.get("duration") or 0.0))


def frames(path: str, sample_fps: float, out_wh: tuple[int, int], start_s: float | None = None,
           duration_s: float | None = None) -> Iterator[np.ndarray]:
    """Yield RGB frames sampled at ``sample_fps`` and resized to ``out_wh``,
    optionally only ``duration_s`` seconds from ``start_s`` (frame 0 is at ``start_s``).
    ffmpeg turns phone video the right way up, so ``out_wh`` is the size as shown."""
    import imageio_ffmpeg

    w, h = out_wh
    gen = imageio_ffmpeg.read_frames(
        path, input_params=["-ss", f"{start_s:.3f}"] if start_s else None,
        output_params=(["-t", f"{duration_s:.3f}"] if duration_s else []) + ["-vf", f"fps={sample_fps},scale={w}:{h}"],
    )
    try:
        next(gen)  # metadata
        for buf in gen:
            yield np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3)
    finally:
        gen.close()


def looks(path: str, sample_fps: float, out_wh: tuple[int, int], squares: list[tuple[int, int, int, int]],
          side: int = 640, start_s: float | None = None, duration_s: float | None = None
          ) -> Iterator[tuple[np.ndarray, list[np.ndarray]]]:
    """Like ``frames``, plus enlarged squares (x1, y1, x2, y2 in source pixels, even numbers) of the
    same moment, each resized to ``side`` (at least as wide as the small whole picture). ffmpeg cuts and
    resizes, so Python never holds a full-size frame."""
    import imageio_ffmpeg

    (w, h), k = out_wh, len(squares)
    cuts = "".join(f"[s{i}]crop={x2 - x1}:{y2 - y1}:{x1}:{y1},scale={side}:{side},format=rgb24[c{i}];"
                   for i, (x1, y1, x2, y2) in enumerate(squares))
    graph = (f"fps={sample_fps},split={k + 1}[s]" + "".join(f"[s{i}]" for i in range(k)) + f";{cuts}"
             f"[s]scale={w}:{h},format=rgb24,pad={side}:{h}[c];[c]" + "".join(f"[c{i}]" for i in range(k))
             + f"vstack=inputs={k + 1}")
    gen = imageio_ffmpeg.read_frames(
        path, input_params=["-ss", f"{start_s:.3f}"] if start_s else None,
        output_params=(["-t", f"{duration_s:.3f}"] if duration_s else []) + ["-vf", graph],
    )
    try:
        next(gen)  # metadata
        for buf in gen:
            a = np.frombuffer(buf, dtype=np.uint8).reshape(h + k * side, side, 3)
            yield np.ascontiguousarray(a[:h, :w]), [a[h + i * side:h + (i + 1) * side] for i in range(k)]
    finally:
        gen.close()


def detect_size(info: VideoInfo, input_size: int) -> tuple[int, int]:
    """Frame size whose longest side equals the detector input (even numbers)."""
    scale = input_size / max(info.width, info.height)
    w = int(round(info.width * scale / 2)) * 2
    h = int(round(info.height * scale / 2)) * 2
    return w, h


CHIPS = ("cpu", "graphics")
DEFAULT_CHIP = "graphics"  # same answers, over four times faster (docs/FAST_CHIP_RESULT.md)


def detector_session(model_path: str, chip: str | None = None):
    """The model, loaded on the main processor ("cpu") or the Mac's graphics chip ("graphics").

    ``chip`` falls back to the ``SCENELOG_CHIP`` setting, then ``DEFAULT_CHIP``.
    On a machine without Apple's Core ML, "graphics" quietly becomes "cpu".
    """
    import onnxruntime as ort

    chip = chip or os.environ.get("SCENELOG_CHIP") or DEFAULT_CHIP
    if chip not in CHIPS:
        raise ValueError(f"unknown chip {chip!r}; expected one of {CHIPS}")
    providers: list = ["CPUExecutionProvider"]
    if chip == "graphics" and "CoreMLExecutionProvider" in ort.get_available_providers():
        providers.insert(0, ("CoreMLExecutionProvider", {
            "ModelFormat": "MLProgram", "MLComputeUnits": "CPUAndGPU", "RequireStaticInputShapes": "1"}))
    return ort.InferenceSession(model_path, providers=providers)


def make_detector(model_path: str, conf_threshold: float = 0.1, chip: str | None = None):
    from visiontrack.detection.yolox_onnx import YoloxDetector

    name = Path(model_path).name
    if name not in DETECTORS:
        raise ValueError(f"unknown detector {name}; expected one of {sorted(DETECTORS)}")
    # VisionTrack on its own always uses the main processor, so SceneLog hands it a loaded model
    return YoloxDetector(
        model_path,
        input_size=DETECTORS[name],
        conf_threshold=conf_threshold,
        class_filter=COCO_PERSON | COCO_VEHICLE,
        session=detector_session(model_path, chip),
        preprocessing="upstream",
    )


@dataclass
class TrackingResult:
    tracks: list[Track]
    info: VideoInfo
    frames: int
    seconds: float  # laptop time spent

    def save(self, path) -> None:
        """Keep the tracks so the rules can be re-run without re-detecting."""
        arrays = {
            "info": np.array([self.info.width, self.info.height, self.info.fps,
                              self.info.duration_s, self.frames, self.seconds], dtype=float),
            "ids": np.array([t.track_id for t in self.tracks], dtype=int),
            "kinds": np.array([t.kind for t in self.tracks]),
        }
        for t in self.tracks:
            arrays[f"t{t.track_id}_times"] = t.times
            arrays[f"t{t.track_id}_boxes"] = t.boxes
        np.savez_compressed(path, **arrays)

    @classmethod
    def load(cls, path) -> TrackingResult:
        z = np.load(path, allow_pickle=False)
        w, h, fps, dur, frames, secs = z["info"]
        tracks = [Track(int(i), str(k), z[f"t{i}_times"], z[f"t{i}_boxes"])
                  for i, k in zip(z["ids"], z["kinds"], strict=True)]
        return cls(tracks, VideoInfo(int(w), int(h), float(fps), float(dur)), int(frames), float(secs))


@dataclass
class Detections:
    """Every detection of a clip, kept so tracking can be re-run without re-detecting.

    Rows: time (s), COCO class, score, box x1 y1 x2 y2 in source pixels.
    """

    rows: np.ndarray  # (N, 7)
    frame_times: np.ndarray  # (F,) every sampled frame, even ones with no detection

    def save(self, path) -> None:
        np.savez_compressed(path, rows=self.rows, frame_times=self.frame_times)

    @classmethod
    def load(cls, path) -> Detections:
        z = np.load(path, allow_pickle=False)
        return cls(z["rows"], z["frame_times"])


def gate_tracker_config():
    """ByteTracker settings for the gate log, fixed on the tuning clips.

    The default motion gate refuses a new track's second sighting when a
    vehicle moves far between frames (a car passing close to the camera moves
    over 100 pixels per frame at 5 frames per second), so passing cars were
    never tracked. The gate log turns that gate off.
    """
    from visiontrack import TrackerConfig

    return TrackerConfig(use_mahalanobis_gating=False)


def stand_tracker_config():
    """Settings for vehicles that stop: as for the gate log, but vehicles the detector is less sure of
    are followed too. Small or half hidden ones often stay below the usual mark while they stand
    (docs/STOPS_MISSES.md)."""
    from visiontrack import TrackerConfig

    return TrackerConfig(use_mahalanobis_gating=False, new_track_thresh=0.4, high_score_thresh=0.4)


def track_detections(dets: Detections, config=None) -> list[Track]:
    """Run VisionTrack's ByteTracker over saved detections."""
    from visiontrack import ByteTracker, Detection, TrackerConfig

    tracker = ByteTracker(config or TrackerConfig(), history_limit=30)
    rows: dict[int, list[tuple[float, int, np.ndarray]]] = {}
    order = np.argsort(dets.rows[:, 0], kind="stable") if len(dets.rows) else np.array([], int)
    by_time: dict[float, list] = {}
    for r in dets.rows[order]:
        by_time.setdefault(float(r[0]), []).append(r)
    for t in dets.frame_times:
        frame_dets = []
        for r in by_time.get(float(t), []):
            group = PERSON if int(r[1]) in COCO_PERSON else VEHICLE
            frame_dets.append(Detection(r[3:7].copy(), score=float(r[2]), class_id=group))
        for obs in tracker.update(frame_dets):
            rows.setdefault(obs.track_id, []).append((float(t), obs.class_id, np.asarray(obs.xyxy, float)))
    tracks = []
    for tid, r in rows.items():
        kinds = [k for _, k, _ in r]
        kind = "vehicle" if kinds.count(VEHICLE) * 2 >= len(kinds) else "person"
        tracks.append(Track(tid, kind, np.array([x[0] for x in r], dtype=float),
                            np.stack([x[2] for x in r], axis=0)))
    return tracks


def _iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    x1, y1 = np.maximum(a[0], b[:, 0]), np.maximum(a[1], b[:, 1])
    x2, y2 = np.minimum(a[2], b[:, 2]), np.minimum(a[3], b[:, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area = lambda r: (r[..., 2] - r[..., 0]) * (r[..., 3] - r[..., 1])  # noqa: E731
    return inter / np.maximum(area(a) + area(b) - inter, 1e-9)


def merge_people(rows: np.ndarray, iou: float = 0.5) -> np.ndarray:
    """Keep one box per person when the whole frame and an enlarged section both saw them.

    Rows are detector rows (time, class, score, x1, y1, x2, y2) of one frame;
    only people are merged, the highest score wins.
    """
    if len(rows) == 0:
        return rows
    is_person = np.isin(rows[:, 1], list(COCO_PERSON))
    people, other = rows[is_person], rows[~is_person]
    people = people[np.argsort(-people[:, 2], kind="stable")]
    keep = []
    for r in people:
        if not keep or _iou(r[3:7], np.array([k[3:7] for k in keep])).max() < iou:
            keep.append(r)
    return np.vstack([other, *keep]) if keep else other


Square = tuple[int, int, int, int]
CLOSER_MARGIN, CLOSER_LEAST_PX, MAX_CLOSER = 0.05, 640, 3


def closer_square(points, size: tuple[int, int]) -> Square:
    """The square to enlarge around a drawn place: the place with a margin, never smaller than
    the detector's own input (enlarging more would add nothing), never larger than the picture."""
    xy = np.clip(np.array(points, float), 0, size)
    (x1, y1), (x2, y2) = xy.min(0), xy.max(0)
    side = int(min(max(CLOSER_LEAST_PX, (1 + 2 * CLOSER_MARGIN) * max(x2 - x1, y2 - y1)), *size)) // 2 * 2
    left = int(np.clip((x1 + x2) / 2 - side / 2, 0, size[0] - side)) // 2 * 2  # even, as the video stores colour
    top = int(np.clip((y1 + y2) / 2 - side / 2, 0, size[1] - side)) // 2 * 2
    return left, top, left + side, top + side


def closer_squares(scene: dict, size: tuple[int, int]) -> list[Square]:
    """One square per place that watches people, when the scene asks for a closer look."""
    if not scene.get("closer_look"):
        return []
    out: list[Square] = []
    for p in scene.get("places", []):
        if "person" not in p.get("look_for", ["vehicle"]):
            continue
        q = closer_square(p.get("line") or p["polygon"], size)
        if q not in out and len(out) < MAX_CLOSER:
            out.append(q)
    return out


def people_in(detector, picture: np.ndarray, square: Square, size: tuple[int, int]) -> list[list[float]]:
    """People in one enlarged square, as (class, score, box in source pixels); anyone cut by an
    inner edge of the square is left to the look at the whole picture."""
    x1, y1, x2, y2 = square
    out = []
    for d in detector.detect(picture):
        b = d.xyxy * ((x2 - x1) / len(picture)) + np.array([x1, y1, x1, y1])
        cut = ((b[0] <= x1 + 2 and x1 > 0) or (b[2] >= x2 - 2 and x2 < size[0])
               or (b[1] <= y1 + 2 and y1 > 0) or (b[3] >= y2 - 2 and y2 < size[1]))
        if d.class_id in COCO_PERSON and not cut:
            out.append([d.class_id, d.score, *b])
    return out


def detect_views(detector, video: str, info: VideoInfo, sample_fps: float, squares: list[Square],
                 start_s: float | None = None, length_s: float | None = None) -> Iterator[tuple[np.ndarray, list]]:
    """(small whole picture, detector rows without their time) for each sampled moment. With
    ``squares``, people are also looked for there, enlarged; everything else stays as it was."""
    small, size = detect_size(info, detector.input_size), (info.width, info.height)
    scale = np.array([info.width / small[0], info.height / small[1]] * 2)
    if not squares:
        for whole in frames(video, sample_fps, small, start_s, length_s):
            yield whole, [[d.class_id, d.score, *(d.xyxy * scale)] for d in detector.detect(whole)]
        return
    for whole, pictures in looks(video, sample_fps, small, squares, detector.input_size, start_s, length_s):
        rows = [[d.class_id, d.score, *(d.xyxy * scale)] for d in detector.detect(whole)]
        for picture, square in zip(pictures, squares, strict=True):
            rows += people_in(detector, picture, square, size)
        if rows:  # one box per person where two looks saw them (the time column is a stand-in)
            rows = merge_people(np.column_stack([np.zeros(len(rows)), np.array(rows, float)]))[:, 1:].tolist()
        yield whole, rows


def detect_clip(
    video: str, detector_path: str, sample_fps: float = 5.0, max_seconds: float | None = None,
    sections: list[tuple[int, int, int, int]] | None = None,
) -> tuple[Detections, VideoInfo, float]:
    """Run the detector on frames sampled at ``sample_fps``; boxes in source pixels.

    ``sections`` (x1, y1, x2, y2 in source pixels) are parts of the picture
    looked at again, enlarged, so small far-away people are found. Only people
    are taken from them; a person cut by a section's inner edge is dropped
    there (the whole frame or a neighbouring section sees them). Each section
    adds about one more detector run per frame.
    """
    info = probe(video)
    detector = make_detector(detector_path)
    size = (info.width, info.height) if sections else detect_size(info, detector.input_size)
    dw, dh = size
    scale = np.array([info.width / dw, info.height / dh] * 2)
    rows, times = [], []
    t0 = time.perf_counter()
    for n, frame in enumerate(frames(video, sample_fps, (dw, dh))):
        t = n / sample_fps
        if max_seconds is not None and t > max_seconds:
            break
        times.append(t)
        found = [[t, d.class_id, d.score, *(d.xyxy * scale)] for d in detector.detect(frame)]
        for x1, y1, x2, y2 in sections or []:
            for d in detector.detect(np.ascontiguousarray(frame[y1:y2, x1:x2])):
                if d.class_id not in COCO_PERSON:
                    continue
                b = d.xyxy + np.array([x1, y1, x1, y1])
                cut = ((b[0] <= x1 + 2 and x1 > 0) or (b[2] >= x2 - 2 and x2 < info.width)
                       or (b[1] <= y1 + 2 and y1 > 0) or (b[3] >= y2 - 2 and y2 < info.height))
                if not cut:
                    found.append([t, d.class_id, d.score, *b])
        if sections and found:
            found = list(merge_people(np.array(found, dtype=float)))
        rows.extend(found)
    arr = np.array(rows, dtype=float).reshape(-1, 7)
    return Detections(arr, np.array(times, dtype=float)), info, time.perf_counter() - t0


def track_clip(
    video: str, detector_path: str, sample_fps: float = 5.0, max_seconds: float | None = None,
    detections_out=None,
) -> TrackingResult:
    """Detect and track people and vehicles; boxes come back in source pixels.

    With ``detections_out``, every detection is also saved there, so tracking
    settings can be changed later without detecting again.
    """
    dets, info, elapsed = detect_clip(video, detector_path, sample_fps, max_seconds)
    if detections_out is not None:
        dets.save(detections_out)
    tracks = track_detections(dets)
    return TrackingResult(tracks, info, len(dets.frame_times), elapsed)
