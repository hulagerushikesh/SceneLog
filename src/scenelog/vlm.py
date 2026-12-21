"""Ask a small vision-language model about one candidate event (stage 3).

The model runs in llama.cpp's local server (``llama-server``) on the laptop's
Apple GPU. One server runs at a time; it is started for a batch of questions
and stopped straight after, so nothing is left running. The prompt and the
question per event type are fixed in docs/MODEL_CHOICE.md and copied here
word for word.
"""
from __future__ import annotations

import base64
import io
import json
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

PROMPT = (
    "These are 3 frames from a fixed outdoor camera, 2 seconds apart, in time "
    "order. {question} Answer on the first line with only YES or NO. On the "
    "second line, describe the vehicle (type and colour) and what happened, in "
    "at most 15 words."
)
QUESTIONS = {
    "vehicle_stops": "Does the vehicle in the middle of the picture come to a stop?",
    "vehicle_starts": "Does the vehicle in the middle of the picture start moving from standstill?",
    "person_enters_vehicle": "Does a person get into the vehicle in the middle of the picture?",
    "person_exits_vehicle": "Does a person get out of the vehicle in the middle of the picture?",
}
CONTEXT = 4096
MAX_TOKENS = 60

# Week 2: the describe-first wording (docs/WEEK2_DEV_VARIANTS.md), word for word.
PROMPT_DESCRIBE_FIRST = (
    "These are 3 frames from a fixed outdoor camera, 2 seconds apart, in time "
    "order. First, in at most 25 words, describe the vehicle (type and colour) "
    "and what the vehicle and any people do across the frames. Then answer this "
    "question on a new last line with only YES or NO: {question}"
)


@dataclass(frozen=True)
class Variant:
    """How one question is asked: which frames, which wording, where the verdict is."""

    name: str
    offsets_s: tuple[float, ...]
    prompt: str
    verdict_last: bool  # True: verdict on the last line, description before it
    max_tokens: int

    def text(self, kind: str) -> str:
        n = str(len(self.offsets_s))
        return self.prompt.replace("These are 3 frames", f"These are {n} frames").format(
            question=QUESTIONS[kind])


FIVE = (-4.0, -2.0, 0.0, 2.0, 4.0)
THREE = (-2.0, 0.0, 2.0)
VARIANTS = {
    "A": Variant("A", THREE, PROMPT, False, MAX_TOKENS),
    "B": Variant("B", THREE, PROMPT_DESCRIBE_FIRST, True, 90),
    "C": Variant("C", FIVE, PROMPT, False, MAX_TOKENS),
    "D": Variant("D", FIVE, PROMPT_DESCRIBE_FIRST, True, 90),
}


@dataclass(frozen=True)
class ModelSpec:
    name: str
    model: Path
    mmproj: Path
    # Compatibility switches only (never sampling or size settings). Moondream's
    # file names its chat format "vicuna", which only the server's older
    # template engine understands, so it needs "--no-jinja".
    extra_args: tuple[str, ...] = ()


@dataclass
class Answer:
    verdict: bool | None  # None when the reply does not start with YES or NO
    description: str
    raw: str
    seconds: float


def parse_reply(text: str) -> tuple[bool | None, str]:
    """First line YES/NO -> verdict; the next non-empty line -> description."""
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if not lines:
        return None, ""
    first = re.sub(r"^[\W_]+", "", lines[0]).upper()
    verdict = True if first.startswith("YES") else False if first.startswith("NO") else None
    desc = lines[1] if len(lines) > 1 else ""
    if verdict is not None and not desc:
        # Some models put both on one line: "YES. A white van stops."
        rest = re.sub(r"^[\W_]*(YES|NO)\b[\W_]*", "", lines[0], flags=re.IGNORECASE)
        desc = rest.strip()
    return verdict, desc


def parse_reply_last(text: str) -> tuple[bool | None, str]:
    """Describe-first replies: the last line that is only YES or NO is the verdict;
    everything before it is the description."""
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    for i in range(len(lines) - 1, -1, -1):
        word = re.sub(r"^[\W_]+", "", lines[i]).upper()
        # The verdict line must be the bare word (an "Answer:" label is allowed), so a
        # description that happens to start with "No ..." is never read as a NO.
        m = re.fullmatch(r"(?:ANSWER\W*)?(YES|NO)[\W_]*", word)
        if m:
            return m.group(1) == "YES", " ".join(lines[:i])
    return None, " ".join(lines)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _jpeg_data_url(image) -> str:
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def peak_memory_bytes(pid: int) -> int | None:
    """Peak physical memory of a process, as macOS's ``footprint`` reports it."""
    try:
        out = subprocess.run(
            ["footprint", "-p", str(pid), "-f", "bytes"],
            capture_output=True, text=True, timeout=30,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"phys_footprint_peak:\s*(\d+)", out)
    return int(m.group(1)) if m else None


def resident_bytes(pid: int) -> int | None:
    """Current resident memory of a process (includes memory-mapped model files)."""
    try:
        out = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)],
                             capture_output=True, text=True, timeout=10).stdout.strip()
        return int(out) * 1024 if out else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


class Server:
    """``with Server(spec) as s: s.ask(images, kind)`` -- always stops the server.

    Memory is measured two ways, because llama.cpp maps model files into memory
    and macOS's "footprint" figure leaves those mapped pages out: the footprint
    peak, and the highest resident size seen while sampling every half second.
    ``peak_bytes`` is the larger of the two.
    """

    def __init__(self, spec: ModelSpec, log_path: Path | None = None, binary: str = "llama-server"):
        self.spec = spec
        self.binary = shutil.which(binary) or binary
        self.port = _free_port()
        self.log_path = log_path
        self.proc: subprocess.Popen | None = None
        self.footprint_peak_bytes: int | None = None
        self.resident_peak_bytes: int = 0
        self._sampling = False
        self._sampler: threading.Thread | None = None

    @property
    def peak_bytes(self) -> int | None:
        vals = [v for v in (self.footprint_peak_bytes, self.resident_peak_bytes) if v]
        return max(vals) if vals else None

    def _sample(self) -> None:
        while self._sampling and self.proc is not None:
            rss = resident_bytes(self.proc.pid)
            if rss:
                self.resident_peak_bytes = max(self.resident_peak_bytes, rss)
            time.sleep(0.5)

    def __enter__(self) -> Server:
        log = open(self.log_path, "w") if self.log_path else subprocess.DEVNULL
        self.proc = subprocess.Popen(
            [self.binary, "-m", str(self.spec.model), "--mmproj", str(self.spec.mmproj),
             "-c", str(CONTEXT), "--temp", "0", "-ngl", "99", "-np", "1",
             # No prompt cache in RAM: every question has new pictures, so the
             # cache (8 GB by default) only grows memory and never helps.
             "--cache-ram", "0",
             "--host", "127.0.0.1", "--port", str(self.port), "--no-ui", *self.spec.extra_args],
            stdout=log, stderr=subprocess.STDOUT,
        )
        deadline = time.time() + 180
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"llama-server exited early (code {self.proc.returncode})")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=2) as r:
                    if json.loads(r.read()).get("status") == "ok":
                        self._sampling = True
                        self._sampler = threading.Thread(target=self._sample, daemon=True)
                        self._sampler.start()
                        return self
            except OSError:
                pass
            time.sleep(1)
        self.__exit__(None, None, None)
        raise TimeoutError("llama-server did not become ready in 180 s")

    def __exit__(self, *exc) -> None:
        if self.proc is None:
            return
        self._sampling = False
        if self._sampler is not None:
            self._sampler.join(timeout=5)
        if self.proc.poll() is None:
            self.footprint_peak_bytes = peak_memory_bytes(self.proc.pid)
            rss = resident_bytes(self.proc.pid)
            if rss:
                self.resident_peak_bytes = max(self.resident_peak_bytes, rss)
            self.proc.terminate()
            try:
                self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=10)
        self.proc = None

    def complete(self, images: list, text: str, max_tokens: int = MAX_TOKENS) -> tuple[str, float]:
        content = [{"type": "image_url", "image_url": {"url": _jpeg_data_url(im)}} for im in images]
        content.append({"type": "text", "text": text})
        body = json.dumps({
            "messages": [{"role": "user", "content": content}],
            "temperature": 0, "max_tokens": max_tokens, "stream": False,
        }).encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/v1/chat/completions", data=body,
            headers={"Content-Type": "application/json"},
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                reply = json.loads(r.read())
        except urllib.error.HTTPError as exc:  # keep the server's reason
            detail = exc.read().decode(errors="replace")[:500]
            raise RuntimeError(f"llama-server refused the request ({exc.code}): {detail}") from exc
        return reply["choices"][0]["message"]["content"] or "", time.perf_counter() - t0

    def ask(self, images: list, kind: str, variant: Variant | None = None) -> Answer:
        v = variant or VARIANTS["A"]
        if len(images) != len(v.offsets_s):
            raise ValueError(f"variant {v.name} expects {len(v.offsets_s)} frames, got {len(images)}")
        raw, secs = self.complete(images, v.text(kind), v.max_tokens)
        verdict, desc = (parse_reply_last if v.verdict_last else parse_reply)(raw)
        return Answer(verdict, desc, raw, secs)
