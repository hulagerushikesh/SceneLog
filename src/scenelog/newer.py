"""The newer detector, RF-DETR small, for places where only vehicles are looked for.

It sees small and faint vehicles that the usual detector misses (docs/DETECTOR_FOR_STOPS.md). It looks at
the whole picture squeezed to 512 x 512. Its scores are put on the usual detector's scale, so everything
after it stays the same. Where people are looked for too, the usual detector is used: that is what those
places were tested with.
"""
from __future__ import annotations

import queue
import threading
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from .tracking import VideoInfo, _iou, frames

SIDE = 512
CLASSES = {1: 0, 3: 2, 4: 3, 6: 5, 8: 7}  # its class numbers -> the usual ones: person, car, motorcycle, bus, truck
MEAN, STD = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)
SCALE = 0.5 / 0.5472  # its 0.5472 is the usual detector's 0.5: settled on 25 December, on vehicles only
KEEP = 0.1  # on the usual scale, as the usual detector
SAME_BOX = 0.45  # doubles are dropped at the same overlap as in the usual detector
READY = 8  # pictures waiting for the graphics chip


def only_vehicles(scene: dict) -> bool:
    places = scene.get("places", [])
    return bool(places) and all(set(p.get("look_for", ["vehicle"])) == {"vehicle"} for p in places)


def boxes(shares: np.ndarray, logits: np.ndarray, size: tuple[int, int]) -> list[list[float]]:
    """(class, score, box in source pixels) from one answer of the model, the surest first."""
    p = SCALE / (1 + np.exp(-logits.astype(float)))
    cls, score = p.argmax(1), p.max(1)
    kept: list[list[float]] = []
    for i in np.argsort(-score):
        if score[i] < KEEP:
            break
        cx, cy, w, h = shares[i].astype(float)
        b = np.array([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2])
        if not kept or _iou(b, np.array([k[2:] for k in kept])).max() < SAME_BOX:
            kept.append([int(cls[i]), min(1.0, float(score[i])), *b])
    scale = np.array([*size, *size], float)
    return [[CLASSES[k[0]], k[1], *(np.array(k[2:]) * scale)] for k in kept if k[0] in CLASSES]


class Newer:
    def __init__(self, model: Path | str):
        """Takes half a minute: the graphics chip makes its own version of the model. Keeping that would cost 500 MB."""
        import onnxruntime as ort

        o = ort.SessionOptions()
        o.log_severity_level = 3
        for name, n in (("batch_size", 1), ("height", SIDE), ("width", SIDE)):
            o.add_free_dimension_override_by_name(name, n)
        providers: list = ["CPUExecutionProvider"]
        if "CoreMLExecutionProvider" in ort.get_available_providers():
            providers.insert(0, ("CoreMLExecutionProvider", {
                "ModelFormat": "MLProgram", "MLComputeUnits": "CPUAndGPU", "RequireStaticInputShapes": "1"}))
        self.session = ort.InferenceSession(str(model), o, providers=providers)

    def views(self, video: str, info: VideoInfo, fps: float, start_s: float | None = None,
              length_s: float | None = None) -> Iterator[tuple[np.ndarray, list]]:
        """(squeezed whole picture, rows without their time) for each sampled moment, like ``detect_views``."""
        line: queue.Queue = queue.Queue(READY)
        stop = threading.Event()

        def put(x) -> None:
            while not stop.is_set():
                try:
                    return line.put(x, timeout=0.5)
                except queue.Full:
                    pass

        def prepare() -> None:  # the next pictures are made ready while the chip works
            try:
                for picture in frames(video, fps, (SIDE, SIDE), start_s, length_s):
                    if stop.is_set():
                        return
                    put((picture, ((picture.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1)[None]))
                put(None)
            except Exception as e:  # noqa: BLE001 - handed to the one who is waiting
                put(e)

        threading.Thread(target=prepare, daemon=True).start()
        try:
            while (got := line.get()) is not None:
                if isinstance(got, Exception):
                    raise got
                shares, logits = self.session.run(["pred_boxes", "logits"], {"pixel_values": got[1]})
                yield got[0], boxes(shares[0], logits[0], (info.width, info.height))
        finally:
            stop.set()
