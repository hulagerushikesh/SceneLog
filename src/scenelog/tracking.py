"""Find and follow people and vehicles (stage 1 of the pipeline).

Video is decoded by ffmpeg at a low, fixed frame rate (5 per second) and
shrunk to the detector's input size on the way in, so Python only ever holds
one small frame. YOLOX finds objects; VisionTrack's ByteTracker
(``visiontrack-mot`` 0.6.0, used as an ordinary dependency) follows them.
"""
from __future__ import annotations

import time
from collections.abc import Iterator
from dataclasses import dataclass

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


def frames(path: str, sample_fps: float, out_wh: tuple[int, int]) -> Iterator[np.ndarray]:
    """Yield RGB frames sampled at ``sample_fps`` and resized to ``out_wh``."""
    import imageio_ffmpeg

    w, h = out_wh
    gen = imageio_ffmpeg.read_frames(
        path, output_params=["-vf", f"fps={sample_fps},scale={w}:{h}"]
    )
    try:
        next(gen)  # metadata
        for buf in gen:
            yield np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3)
    finally:
        gen.close()


def detect_size(info: VideoInfo, input_size: int) -> tuple[int, int]:
    """Frame size whose longest side equals the detector input (even numbers)."""
    scale = input_size / max(info.width, info.height)
    w = int(round(info.width * scale / 2)) * 2
    h = int(round(info.height * scale / 2)) * 2
    return w, h


def make_detector(model_path: str, conf_threshold: float = 0.1):
    from pathlib import Path

    from visiontrack.detection.yolox_onnx import YoloxDetector

    name = Path(model_path).name
    if name not in DETECTORS:
        raise ValueError(f"unknown detector {name}; expected one of {sorted(DETECTORS)}")
    return YoloxDetector(
        model_path,
        input_size=DETECTORS[name],
        conf_threshold=conf_threshold,
        class_filter=COCO_PERSON | COCO_VEHICLE,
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


def detect_clip(
    video: str, detector_path: str, sample_fps: float = 5.0, max_seconds: float | None = None,
) -> tuple[Detections, VideoInfo, float]:
    """Run the detector on frames sampled at ``sample_fps``; boxes in source pixels."""
    info = probe(video)
    detector = make_detector(detector_path)
    dw, dh = detect_size(info, detector.input_size)
    scale = np.array([info.width / dw, info.height / dh] * 2)
    rows, times = [], []
    t0 = time.perf_counter()
    for n, frame in enumerate(frames(video, sample_fps, (dw, dh))):
        t = n / sample_fps
        if max_seconds is not None and t > max_seconds:
            break
        times.append(t)
        for d in detector.detect(frame):
            rows.append([t, d.class_id, d.score, *(d.xyxy * scale)])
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
