"""Where the detector file is, and how to know it is the right one. Standard library only."""
from __future__ import annotations

import hashlib
from pathlib import Path

DETECTOR = "models/detector/yolox_s.onnx"
DETECTOR_SHA256 = "c5c2d13e59ae883e6af3b45daea64af4833a4951c92d116ec270d9ddbe998063"
CLOSER = "models/detector/rfdetr_small.onnx"  # names a vehicle's kind; SceneLog works without it and then only says "vehicle"
CLOSER_SHA256 = "121cc1476a7b69d865ca4bdc2bca59a3239020d227e4c3f35a811bef81aeb7f1"


def detector_file(root: Path, name: str = DETECTOR) -> Path:
    """Inside the SceneLog folder, or in the data folder beside it, where our own tests keep it."""
    inside, beside = Path(root) / name, Path(root).parent / "scenelog-data" / name
    return beside if beside.exists() and not inside.exists() else inside


def is_detector(path: Path, sha256: str | None = None) -> bool:
    """Exactly the file every test was run with, and all of it: the usual detector unless another checksum is given."""
    return Path(path).is_file() and hashlib.sha256(Path(path).read_bytes()).hexdigest() == (sha256 or DETECTOR_SHA256)
