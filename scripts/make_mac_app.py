"""Build SceneLog as an ordinary Mac app, with everything it needs inside.

Makes ``dist/SceneLog.app`` and ``dist/SceneLog.dmg`` (open it, drag SceneLog
onto Applications, done). Whoever gets it needs no Python, no commands and no
further downloads. Nothing is fetched while building either: the packages come
from this project's own ``.venv``, where they are checked against
``requirements.txt``, the two detector files from where the app finds it, Python
from a copy that can be moved (python-build-standalone, which ``uv python
install 3.12`` keeps under ``~/.local/share/uv/python``), and the video program
from ``scripts/make_video_tool.py``. The example video comes from
``scripts/make_example.py``.

Wherever ``SceneLog.dmg`` is offered, the source of the video program (the
``ffmpeg-*.tar.xz`` that is copied beside it) has to be offered too.

The app is signed for this Mac only. On another Mac, macOS asks once for "Open
Anyway" (docs/START.md) until it is signed with an Apple developer account.

Usage::

    .venv/bin/python -I scripts/make_mac_app.py
"""
from __future__ import annotations

import argparse
import plistlib
import shutil
import subprocess
import sys
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from make_video_tool import VERSION as FFMPEG  # noqa: E402

from scenelog.files import CLOSER, CLOSER_SHA256, DETECTOR, DETECTOR_SHA256, detector_file, is_detector  # noqa: E402

VERSION = "0.1"
BUILD = "2"  # one more for every file that people can download; shown in About SceneLog
MACOS = "15.0"
FOR_TESTS = {"pytest", "pluggy", "iniconfig", "pygments"}  # in requirements.txt, but not needed to run the app
SCRIPTS = ("app.py", "phone_run.py", "live_camera.py", "gate_side.py", "scene_run.py")
NOT_NEEDED = ("test", "idlelib", "tkinter", "turtledemo", "turtle.py", "ensurepip", "lib2to3", "pydoc_data", "config-3.12-darwin",
              "site-packages", "__pycache__")
READ_ME = """SceneLog's own code is under the MIT licence (SceneLog.txt): https://github.com/hulagerushikesh/SceneLog

It comes with work by other people, each under its own licence, in the files beside this one.

FFmpeg {ffmpeg} is here twice: as a separate program that reads and writes video files (app/bin/ffmpeg), and as
libraries inside OpenCV (cv2/.dylibs). Both are used unchanged under the GNU Lesser General Public License,
version 2.1 or later (FFmpeg.txt). The source code is offered beside the app on
https://github.com/hulagerushikesh/SceneLog/releases as ffmpeg-{ffmpeg}.tar.xz, and how the program was built is in
scripts/make_video_tool.py in SceneLog's code. You may replace either with your own build.

Two detectors find people and vehicles in the picture. YOLOX-S is by Megvii
(https://github.com/Megvii-BaseDetection/YOLOX), unchanged, under the Apache License 2.0 (YOLOX.txt). RF-DETR small is
by Roboflow (https://github.com/roboflow/rf-detr), under the Apache License 2.0 (RF-DETR.txt); it is used unchanged as
converted by the ONNX community on Hugging Face (https://huggingface.co/onnx-community/rfdetr_small-ONNX).

The example video (app/example) is from the MEVA dataset by Kitware Inc. and IARPA (https://mevadata.org), under
CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). It was shortened and made smaller, and heads were blurred.
"""


def run(*cmd) -> None:
    subprocess.run([str(c) for c in cmd], check=True)


def icon(to: Path, work: Path) -> None:
    """A camera's eye above three diary lines."""
    from PIL import Image, ImageDraw

    n = 2048
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((200, 200, 1848, 1848), 370, fill="#14577f")
    for r, colour in ((320, "#fcfdfd"), (200, "#14577f"), (100, "#fcfdfd")):
        d.ellipse((1024 - r, 740 - r, 1024 + r, 740 + r), fill=colour)
    for y, x in ((1200, 1500), (1360, 1500), (1520, 1180)):
        d.rounded_rectangle((548, y, x, y + 72), 36, fill="#dceaf3")
    folder = work / "SceneLog.iconset"
    folder.mkdir()
    for s in (16, 32, 128, 256, 512):
        im.resize((s, s), Image.LANCZOS).save(folder / f"icon_{s}x{s}.png")
        im.resize((2 * s, 2 * s), Image.LANCZOS).save(folder / f"icon_{s}x{s}@2x.png")
    run("iconutil", "-c", "icns", folder, "-o", to)


def wanted() -> list[tuple[str, str]]:
    lines = [t.strip() for t in (ROOT / "requirements.txt").read_text().splitlines()]
    pairs = [tuple(t.split("==")) for t in lines if t and not t.startswith("#")]
    return [(name, version) for name, version in pairs if name not in FOR_TESTS]


def licence_files(folder: Path) -> list[Path]:
    """Every licence text a package brings, each once."""
    found = [f for f in sorted(folder.rglob("*")) if f.is_file() and any(w in f.name.lower() for w in ("licen", "copying", "notice"))
             and f.suffix.lower() in ("", ".txt", ".md", ".apache", ".bsd")]
    return list({f.read_bytes(): f for f in reversed(found)}.values())[::-1]


def licences(to: Path, python: Path, site: Path, tool: Path) -> None:
    to.mkdir()
    (to / "READ ME.txt").write_text(READ_ME.format(ffmpeg=FFMPEG))
    shutil.copy2(ROOT / "LICENSE", to / "SceneLog.txt")
    shutil.copy2(python / "lib/python3.12/LICENSE.txt", to / "Python.txt")
    shutil.copy2(tool / "COPYING.LGPLv2.1", to / "FFmpeg.txt")
    apache = (site / f"packaging-{dict(wanted())['packaging']}.dist-info/licenses/LICENSE.APACHE").read_text()
    for detector, owner in (("YOLOX", "Copyright (c) 2021-2022 Megvii Inc. All rights reserved."), ("RF-DETR", "Copyright 2025 Roboflow, Inc.")):
        (to / f"{detector}.txt").write_text(f"{owner}\n\n{apache}")
    for info in sorted(site.glob("*.dist-info")):
        name = info.name.removesuffix(".dist-info").rsplit("-", 1)[0]
        texts = licence_files(info) or licence_files(site / name)
        if not texts:
            raise SystemExit(f"{name} brings no licence text")
        (to / f"{name}.txt").write_text("\n\n".join(f"--- {t.name}\n\n{t.read_text(errors='replace')}" for t in texts))


def packages(to: Path) -> None:
    to.mkdir()
    for name, version in wanted():
        d = distribution(name)
        if d.version != version:
            raise SystemExit(f"{name} is {d.version} here, but requirements.txt says {version}")
        base = Path(d.locate_file("")).resolve()
        for f in d.files or []:
            src = Path(d.locate_file(f)).resolve()
            if not src.is_relative_to(base) or "__pycache__" in f.parts or f.match("imageio_ffmpeg/binaries/ffmpeg*"):
                continue  # its commands, what Python makes again, and the GPL video program (ours is used)
            out = to / src.relative_to(base)
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, out)


def build(python: Path, tool: Path, dist: Path) -> Path:
    detectors = {DETECTOR: DETECTOR_SHA256, CLOSER: CLOSER_SHA256}
    for name, sha256 in detectors.items():
        if not is_detector(detector_file(ROOT, name), sha256):
            raise SystemExit(f"{name} is missing or is not the tested file. docs/DOWNLOADS.md says where it comes from.")
    if not (python / "bin/python3.12").exists():
        raise SystemExit(f"There is no Python 3.12 that can be moved in {python}. Get one with: uv python install 3.12")
    if not (tool / "ffmpeg").exists():
        raise SystemExit(f"There is no video program in {tool}. Build it first: scripts/make_video_tool.py")
    if not (ROOT / "example/example.json").exists():
        raise SystemExit("There is no example video. Make it first: scripts/make_example.py")
    work = dist / "work"
    app = dist / "SceneLog.app"
    for old in (work, app):
        shutil.rmtree(old, ignore_errors=True)
    inside = app / "Contents"
    resources = inside / "Resources"
    for d in (work, inside / "MacOS", resources):
        d.mkdir(parents=True)

    run("swiftc", "-O", "-parse-as-library", "-target", f"arm64-apple-macos{MACOS}", ROOT / "mac/SceneLog.swift", "-o", inside / "MacOS/SceneLog")
    icon(resources / "SceneLog.icns", work)
    (inside / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleName": "SceneLog", "CFBundleDisplayName": "SceneLog", "CFBundleIdentifier": "io.github.hulagerushikesh.scenelog",
        "CFBundleExecutable": "SceneLog", "CFBundleIconFile": "SceneLog", "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": VERSION, "CFBundleVersion": BUILD, "LSMinimumSystemVersion": MACOS,
        "LSApplicationCategoryType": "public.app-category.utilities", "NSHighResolutionCapable": True,
        "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True},
        "NSLocalNetworkUsageDescription": "SceneLog reaches your cameras on this network when you connect a live camera.",
        "NSHumanReadableCopyright": "MIT licence. Everything stays on this Mac."}))

    code = resources / "app"
    shutil.copytree(ROOT / "src/scenelog", code / "src/scenelog", ignore=shutil.ignore_patterns("__pycache__"))
    (code / "scripts").mkdir()
    for s in SCRIPTS:
        shutil.copy2(ROOT / "scripts" / s, code / "scripts" / s)
    (code / DETECTOR).parent.mkdir(parents=True)
    for name in detectors:
        shutil.copy2(detector_file(ROOT, name), code / name)

    shutil.copytree(ROOT / "example", code / "example")

    (code / "bin").mkdir()
    shutil.copy2(tool / "ffmpeg", code / "bin/ffmpeg")

    py, lib = resources / "python", resources / "python/lib/python3.12"
    (py / "bin").mkdir(parents=True)
    shutil.copy2(python / "bin/python3.12", py / "bin/python3.12")
    shutil.copytree(python / "lib/python3.12", lib, symlinks=True, ignore=shutil.ignore_patterns(*NOT_NEEDED))
    shutil.copy2(python / "lib/libpython3.12.dylib", py / "lib/libpython3.12.dylib")
    packages(lib / "site-packages")
    licences(resources / "Licences", python, lib / "site-packages", tool)

    # Python notes the folder it came from in two places; whoever gets the app has no use for this Mac's folder names
    dylib, notes = py / "lib/libpython3.12.dylib", lib / "_sysconfigdata__darwin_darwin.py"
    run("install_name_tool", "-id", "@rpath/libpython3.12.dylib", dylib)
    run("codesign", "--force", "--sign", "-", dylib)
    notes.write_text(notes.read_text().replace(str(python), "/python"))
    # made now and never checked again, so running the app changes nothing in it and its signature stays right
    run(py / "bin/python3.12", "-I", "-B", "-m", "compileall", "-f", "-q", "-j", "4", "--invalidation-mode", "unchecked-hash",
        "-s", app, "-p", "/SceneLog.app", lib, code)
    home = str(Path.home()).encode()
    told = [f for f in app.rglob("*") if f.is_file() and home in f.read_bytes()]
    if told:
        raise SystemExit(f"These files in the app name this Mac's home folder: {told[:5]}")
    run("codesign", "--force", "--sign", "-", app)
    run("codesign", "--verify", "--strict", app)
    shutil.rmtree(work)
    return app


def disk_image(app: Path) -> Path:
    """The file people download: SceneLog beside a link to Applications."""
    dmg, folder = app.with_name("SceneLog.dmg"), app.with_name("image")
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    run("cp", "-Rc", app, folder / app.name)  # shares the disk space with the app
    (folder / "Applications").symlink_to("/Applications")
    run("hdiutil", "create", "-quiet", "-ov", "-volname", "SceneLog", "-srcfolder", folder, "-format", "ULFO", dmg)
    shutil.rmtree(folder)
    return dmg


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", type=Path, help="the folder of a Python 3.12 that can be moved")
    ap.add_argument("--video-tool", type=Path, default=ROOT / "dist/video-tool", help="the folder scripts/make_video_tool.py made")
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    args = ap.parse_args()
    kept = sorted((Path.home() / ".local/share/uv/python").glob("cpython-3.12.*-macos-aarch64-none"))
    python = args.python or (kept[-1] if kept else Path("no-python"))
    app = build(python, args.video_tool, args.out)
    dmg = disk_image(app)
    source = f"ffmpeg-{FFMPEG}.tar.xz"
    shutil.copy2(args.video_tool / source, args.out / source)
    size = sum(f.stat().st_size for f in app.rglob("*") if f.is_file() and not f.is_symlink())
    print(f"{app}  {size / 1e6:.0f} MB\n{dmg}  {dmg.stat().st_size / 1e6:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
