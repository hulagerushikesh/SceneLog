"""The first double-click: what it checks, asks and fetches. Nothing here uses the internet."""
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from scenelog import files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import start  # noqa: E402

GOOD = ("Darwin", "arm64", "15.1", (3, 12), 50.0)


@pytest.fixture
def small_detector(monkeypatch):
    """Lets a few bytes stand in for the 36 MB file."""
    body = b"the detector"
    monkeypatch.setattr(files, "DETECTOR_SHA256", hashlib.sha256(body).hexdigest())
    return body


def test_the_detector_library_sends_nothing_home(tmp_path):
    """Loading SceneLog first must stop it leaving its device number behind, which it needs for sending."""
    code = (f"import sys; sys.path.insert(0, {str(ROOT / 'src')!r}); import scenelog, onnxruntime as o; "
            "o.SessionOptions(); o.get_available_providers()")
    subprocess.run([sys.executable, "-I", "-c", code], check=True, env={"HOME": str(tmp_path)})
    assert not list(tmp_path.rglob("*onnxruntime*"))


def test_a_fitting_mac_passes_and_others_hear_why():
    assert start.unfit(*GOOD) is None
    assert "Apple chip" in start.unfit("Darwin", "x86_64", *GOOD[2:])
    assert "macOS 15" in start.unfit(*GOOD[:2], "14.7", *GOOD[3:])
    assert "Python 3.12 to 3.14" in start.unfit(*GOOD[:3], (3, 15), 50.0)
    assert "0.5 GB free" in start.unfit(*GOOD[:4], 0.5)


def test_every_package_has_one_exact_version():
    want = start.wanted(start.PACKAGES.read_text())
    assert len(want) > 10 and all(w.count("==") == 1 for w in want)


def test_missing_and_wrong_versions_are_found():
    have = f"pytest=={pytest.__version__}"
    assert start.missing_packages(Path(sys.executable), [have, "pytest==0.1", "no-such-thing==1"]) == ["pytest==0.1", "no-such-thing==1"]
    assert start.missing_packages(Path("/nowhere/python"), [have]) == [have]


def test_detector_inside_the_folder_comes_first(tmp_path):
    root = tmp_path / "SceneLog"
    inside, beside = root / files.DETECTOR, tmp_path / "scenelog-data" / files.DETECTOR
    assert files.detector_file(root) == inside
    beside.parent.mkdir(parents=True)
    beside.write_bytes(b"x")
    assert files.detector_file(root) == beside
    inside.parent.mkdir(parents=True)
    inside.write_bytes(b"x")
    assert files.detector_file(root) == inside


def test_each_detector_has_its_own_checksum(tmp_path, small_detector):
    other = tmp_path / "other.onnx"
    other.write_bytes(b"other")
    assert files.is_detector(other, hashlib.sha256(b"other").hexdigest()) and not files.is_detector(other)
    assert not files.is_detector(other, files.CLOSER_SHA256)


def test_detector_is_kept_only_when_it_is_the_right_one(tmp_path, small_detector):
    served, to = tmp_path / "served.onnx", tmp_path / "models/detector/yolox_s.onnx"
    served.write_bytes(small_detector[:-1])  # cut short
    with pytest.raises(start.Stop, match="thrown away"):
        start.fetch_detector(to, served.as_uri())
    assert not list(to.parent.iterdir())
    served.write_bytes(small_detector)
    start.fetch_detector(to, served.as_uri())
    assert to.read_bytes() == small_detector and len(list(to.parent.iterdir())) == 1


def test_no_connection_says_so_and_leaves_nothing(tmp_path):
    to = tmp_path / "yolox_s.onnx"
    with pytest.raises(start.Stop, match="internet"):
        start.fetch_detector(to, (tmp_path / "not-there").as_uri())
    assert not list(tmp_path.iterdir())


def test_nothing_is_fetched_without_a_yes(tmp_path, monkeypatch):
    monkeypatch.setattr(start, "ROOT", tmp_path)
    monkeypatch.setattr(start, "missing_packages", lambda *_: ["numpy==1"])
    monkeypatch.setattr(start, "unfit", lambda *_: None)
    monkeypatch.setattr("builtins.input", lambda *_: "")
    for name in ("install", "fetch_detector"):
        monkeypatch.setattr(start, name, lambda *_: pytest.fail("fetched without a yes"))
    with pytest.raises(start.Stop, match="Nothing was fetched"):
        start.get_ready(tmp_path / ".venv/bin/python")


def test_a_ready_copy_asks_nothing(tmp_path, monkeypatch, small_detector):
    (tmp_path / files.DETECTOR).parent.mkdir(parents=True)
    (tmp_path / files.DETECTOR).write_bytes(small_detector)
    monkeypatch.setattr(start, "ROOT", tmp_path)
    monkeypatch.setattr(start, "missing_packages", lambda *_: [])
    monkeypatch.setattr("builtins.input", lambda *_: pytest.fail("asked"))
    start.get_ready(tmp_path / ".venv/bin/python")


def test_the_double_click_file_can_run():
    name = "SceneLog.command"
    assert (ROOT / name).stat().st_mode & 0o111
    assert subprocess.run(["/bin/sh", "-n", str(ROOT / name)]).returncode == 0
