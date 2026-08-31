# FlowLocal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Offline push-to-talk dictation for macOS (Intel): hold right Option, speak German or English, release, cleaned-up text is pasted into the active app.

**Architecture:** Single Python process running a rumps menu bar app. Pipeline: HotkeyListener (pynput) → Recorder (sounddevice) → Transcriber (faster-whisper, CPU int8) → PostProcessor (rule-based) → Injector (clipboard + simulated Cmd-V). Optional Ollama cleanup behind a config flag.

**Tech Stack:** Python 3.13 (system `/usr/local/bin/python3`), venv + pip, rumps, pynput, sounddevice, numpy, faster-whisper (ctranslate2 4.8.1 has cp313 x86_64 wheels — verified), pyobjc (Cocoa + Quartz), pytest.

## Global Constraints

- Target machine: Intel Mac (i7-9750H, 32 GB RAM), macOS 26.3 — CPU-only inference, `compute_type="int8"`
- Languages: German + English only, Whisper auto-detect per utterance
- Fully offline: no network calls except optional `http://localhost:11434` (Ollama)
- Config lives in `~/.config/flowlocal/` (`config.toml`, `dictionary.txt`)
- Filler-word lists contain ONLY unambiguous fillers (ähm/äh/hm/um/uh/erm variants). Never remove real words like "halt", "like", "also"
- All source in `flowlocal/` package, tests in `tests/`, conventional commits (feat:/fix:/docs:/test:)
- Project root: `~/Projects/flowlocal`

---

### Task 1: Scaffold + Config module

**Files:**
- Create: `requirements.txt`, `.gitignore`, `flowlocal/__init__.py`, `flowlocal/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `Config` dataclass with fields `hotkey: str = "alt_r"`, `model: str = "small"`, `sounds: bool = False`, `ollama_enabled: bool = False`, `ollama_model: str = "qwen3:4b"`, `min_duration_s: float = 0.5`; `load_config(path: Path | None = None) -> Config`; constant `CONFIG_DIR: Path` (`~/.config/flowlocal`)

- [ ] **Step 1: Scaffold project**

```bash
cd ~/Projects/flowlocal
python3 -m venv .venv
source .venv/bin/activate
```

Create `requirements.txt`:

```
rumps>=0.4
pynput>=1.7
sounddevice>=0.5
numpy>=2.0
faster-whisper>=1.1
pyobjc-framework-Cocoa>=10.0
pyobjc-framework-Quartz>=10.0
pytest>=8.0
```

Create `.gitignore`:

```
.venv/
__pycache__/
*.pyc
.pytest_cache/
```

Create empty `flowlocal/__init__.py` and empty `tests/__init__.py`.

```bash
pip install -r requirements.txt
```

Expected: all packages install without errors (ctranslate2 pulls the cp313 macosx_x86_64 wheel).

- [ ] **Step 2: Write the failing test**

`tests/test_config.py`:

```python
from pathlib import Path

from flowlocal.config import Config, load_config


def test_defaults_when_no_file(tmp_path: Path):
    cfg = load_config(tmp_path / "nonexistent.toml")
    assert cfg.hotkey == "alt_r"
    assert cfg.model == "small"
    assert cfg.sounds is False
    assert cfg.ollama_enabled is False
    assert cfg.min_duration_s == 0.5


def test_loads_values_from_toml(tmp_path: Path):
    p = tmp_path / "config.toml"
    p.write_text('hotkey = "cmd_r"\nmodel = "turbo"\nsounds = true\n')
    cfg = load_config(p)
    assert cfg.hotkey == "cmd_r"
    assert cfg.model == "turbo"
    assert cfg.sounds is True
    # unspecified keys keep defaults
    assert cfg.ollama_enabled is False


def test_ignores_unknown_keys(tmp_path: Path):
    p = tmp_path / "config.toml"
    p.write_text('hotkey = "alt_r"\nbogus_key = 42\n')
    cfg = load_config(p)  # must not raise
    assert cfg.hotkey == "alt_r"
```

- [ ] **Step 3: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError` / `ImportError` (flowlocal.config missing)

- [ ] **Step 4: Write minimal implementation**

`flowlocal/config.py`:

```python
"""Load user config from ~/.config/flowlocal/config.toml."""
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "flowlocal"


@dataclass
class Config:
    hotkey: str = "alt_r"
    model: str = "small"
    sounds: bool = False
    ollama_enabled: bool = False
    ollama_model: str = "qwen3:4b"
    min_duration_s: float = 0.5


def load_config(path: Path | None = None) -> Config:
    if path is None:
        path = CONFIG_DIR / "config.toml"
    if not path.exists():
        return Config()
    data = tomllib.loads(path.read_text())
    known = {f.name for f in fields(Config)}
    return Config(**{k: v for k, v in data.items() if k in known})
```

- [ ] **Step 5: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_config.py -v`
Expected: 3 PASSED

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "feat: project scaffold and config module"
```

---

### Task 2: Dictionary module

**Files:**
- Create: `flowlocal/dictionary.py`
- Test: `tests/test_dictionary.py`

**Interfaces:**
- Consumes: `CONFIG_DIR` from `flowlocal.config`
- Produces: `load_dictionary(path: Path | None = None) -> tuple[list[str], dict[str, str]]` (terms, replacements); `build_initial_prompt(terms: list[str]) -> str`

Dictionary file format (`~/.config/flowlocal/dictionary.txt`): one entry per line. A bare line is a term (helps Whisper spell it). A `wrong=right` line is a post-transcription replacement; the right side is also used as a term. `#` starts a comment.

- [ ] **Step 1: Write the failing test**

`tests/test_dictionary.py`:

```python
from pathlib import Path

from flowlocal.dictionary import build_initial_prompt, load_dictionary


def test_missing_file_gives_empty(tmp_path: Path):
    terms, repl = load_dictionary(tmp_path / "nope.txt")
    assert terms == []
    assert repl == {}


def test_parses_terms_and_replacements(tmp_path: Path):
    p = tmp_path / "dictionary.txt"
    p.write_text(
        "# my terms\n"
        "Sveag\n"
        "\n"
        "sfe ag=SVE AG\n"
        "Obsidian\n"
    )
    terms, repl = load_dictionary(p)
    assert terms == ["Sveag", "SVE AG", "Obsidian"]
    assert repl == {"sfe ag": "SVE AG"}


def test_initial_prompt():
    assert build_initial_prompt([]) == ""
    assert build_initial_prompt(["Sveag", "SVE AG"]) == "Sveag, SVE AG"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_dictionary.py -v`
Expected: FAIL with ImportError

- [ ] **Step 3: Write minimal implementation**

`flowlocal/dictionary.py`:

```python
"""Custom terms and replacement rules from ~/.config/flowlocal/dictionary.txt."""
from pathlib import Path

from flowlocal.config import CONFIG_DIR


def load_dictionary(path: Path | None = None) -> tuple[list[str], dict[str, str]]:
    if path is None:
        path = CONFIG_DIR / "dictionary.txt"
    terms: list[str] = []
    replacements: dict[str, str] = {}
    if not path.exists():
        return terms, replacements
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            wrong, right = line.split("=", 1)
            replacements[wrong.strip()] = right.strip()
            terms.append(right.strip())
        else:
            terms.append(line)
    return terms, replacements


def build_initial_prompt(terms: list[str]) -> str:
    return ", ".join(terms)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_dictionary.py -v`
Expected: 3 PASSED

- [ ] **Step 5: Commit**

```bash
git add flowlocal/dictionary.py tests/test_dictionary.py
git commit -m "feat: dictionary with terms and replacement rules"
```

---

### Task 3: PostProcessor

**Files:**
- Create: `flowlocal/postprocess.py`
- Test: `tests/test_postprocess.py`

**Interfaces:**
- Produces: `postprocess(text: str, replacements: dict[str, str]) -> str` (full pipeline); internals `remove_fillers(text) -> str`, `apply_replacements(text, replacements) -> str`, `normalize(text) -> str`

Rules: only unambiguous fillers are removed (see Global Constraints). Replacements are case-insensitive on the match side. Normalization: collapse whitespace, no space before punctuation, capitalize sentence starts (incl. German umlauts).

- [ ] **Step 1: Write the failing test**

`tests/test_postprocess.py`:

```python
from flowlocal.postprocess import postprocess, remove_fillers


def test_removes_german_fillers():
    assert remove_fillers("Ähm, ich wollte äh sagen") == "ich wollte sagen"


def test_removes_english_fillers():
    assert remove_fillers("Um, I think, uh, we should go") == "I think, we should go"


def test_keeps_real_words():
    # "halt" and "like" are real words and must survive
    assert "halt" in remove_fillers("halt die Klappe")
    assert "like" in remove_fillers("I like this")


def test_filler_inside_word_untouched():
    assert remove_fillers("Umbau der Zähmung") == "Umbau der Zähmung"


def test_replacements_case_insensitive():
    out = postprocess("wir nutzen sfe ag heute", {"sfe ag": "SVE AG"})
    assert "SVE AG" in out


def test_normalize_spacing_and_caps():
    out = postprocess("hallo  welt . wie geht es ?  ähm gut", {})
    assert out == "Hallo welt. Wie geht es? Gut"


def test_empty_input():
    assert postprocess("", {}) == ""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_postprocess.py -v`
Expected: FAIL with ImportError

- [ ] **Step 3: Write minimal implementation**

`flowlocal/postprocess.py`:

```python
"""Rule-based cleanup of raw transcripts: fillers, replacements, normalization."""
import re

# Only unambiguous fillers. Never real words ("halt", "like", "also").
FILLERS = [
    "ähm", "ähh", "äh", "ehm", "öhm",   # German
    "um", "uhm", "uh", "erm",            # English
    "hmm", "hm", "mhm",                  # both
]

_WORD = r"[\wäöüÄÖÜß]"
_FILLER_RE = re.compile(
    r"(?<!" + _WORD + r")(?:" + "|".join(FILLERS) + r")(?!" + _WORD + r")[,.]?\s*",
    re.IGNORECASE,
)


def remove_fillers(text: str) -> str:
    return _FILLER_RE.sub("", text).strip(" ,")


def apply_replacements(text: str, replacements: dict[str, str]) -> str:
    for wrong, right in replacements.items():
        text = re.sub(re.escape(wrong), right, text, flags=re.IGNORECASE)
    return text


def normalize(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.!?;:])", r"\1", text)
    text = re.sub(
        r"(^|[.!?]\s+)([a-zäöü])",
        lambda m: m.group(1) + m.group(2).upper(),
        text,
    )
    return text


def postprocess(text: str, replacements: dict[str, str]) -> str:
    if not text.strip():
        return ""
    return normalize(apply_replacements(remove_fillers(text), replacements))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_postprocess.py -v`
Expected: 7 PASSED. If a regex edge case fails, fix the regex — do NOT weaken the test.

- [ ] **Step 5: Run full suite and commit**

Run: `.venv/bin/pytest -v` — Expected: all tests pass.

```bash
git add flowlocal/postprocess.py tests/test_postprocess.py
git commit -m "feat: rule-based transcript post-processing"
```

---

### Task 4: Recorder

**Files:**
- Create: `flowlocal/recorder.py`, `scripts/check_recorder.py`

**Interfaces:**
- Produces: `SAMPLE_RATE = 16000`; class `Recorder` with `start() -> None`, `stop() -> np.ndarray` (float32 mono at 16 kHz, shape `(n,)`), `duration_s(audio: np.ndarray) -> float` module function

Hardware-dependent — verified with a manual check script instead of pytest.

- [ ] **Step 1: Write implementation**

`flowlocal/recorder.py`:

```python
"""Microphone capture: 16 kHz mono float32, buffered in RAM."""
import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16000


def duration_s(audio: np.ndarray) -> float:
    return len(audio) / SAMPLE_RATE


class Recorder:
    def __init__(self) -> None:
        self._chunks: list[np.ndarray] = []
        self._stream: sd.InputStream | None = None

    def start(self) -> None:
        if self._stream is not None:
            return  # already recording
        self._chunks = []
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="float32",
            callback=self._callback,
        )
        self._stream.start()

    def _callback(self, indata, frames, time, status) -> None:
        self._chunks.append(indata.copy())

    def stop(self) -> np.ndarray:
        if self._stream is None:
            return np.zeros(0, dtype=np.float32)
        self._stream.stop()
        self._stream.close()
        self._stream = None
        if not self._chunks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(self._chunks)[:, 0]
```

- [ ] **Step 2: Write manual check script**

`scripts/check_recorder.py`:

```python
"""Manual check: records 3 seconds, prints stats, writes /tmp/flowlocal_check.wav."""
import time
import wave

import numpy as np

from flowlocal.recorder import Recorder, SAMPLE_RATE, duration_s

rec = Recorder()
print("Recording 3 seconds — say something...")
rec.start()
time.sleep(3)
audio = rec.stop()
print(f"samples={len(audio)} duration={duration_s(audio):.2f}s "
      f"peak={np.abs(audio).max():.3f}")
with wave.open("/tmp/flowlocal_check.wav", "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SAMPLE_RATE)
    w.writeframes((audio * 32767).astype(np.int16).tobytes())
print("Wrote /tmp/flowlocal_check.wav — play it: afplay /tmp/flowlocal_check.wav")
```

- [ ] **Step 3: Verify manually**

Run: `.venv/bin/python scripts/check_recorder.py` (grant microphone permission when macOS asks)
Expected: `duration≈3.0s`, `peak > 0.01` (not silence). Then `afplay /tmp/flowlocal_check.wav` — you hear your voice.

- [ ] **Step 4: Commit**

```bash
git add flowlocal/recorder.py scripts/check_recorder.py
git commit -m "feat: microphone recorder with manual check script"
```

---

### Task 5: Transcriber + model benchmark

**Files:**
- Create: `flowlocal/transcriber.py`, `scripts/benchmark_models.py`

**Interfaces:**
- Consumes: audio `np.ndarray` float32 16 kHz from Task 4
- Produces: class `Transcriber(model_name: str)` with `transcribe(audio: np.ndarray, initial_prompt: str = "") -> str`. Model names passed straight to faster-whisper: `"small"`, `"turbo"` (= large-v3-turbo)

- [ ] **Step 1: Write implementation**

`flowlocal/transcriber.py`:

```python
"""faster-whisper wrapper: CPU int8, DE/EN auto-detect."""
import numpy as np
from faster_whisper import WhisperModel


class Transcriber:
    def __init__(self, model_name: str = "small") -> None:
        # Downloads the model on first use (~/.cache/huggingface)
        self.model = WhisperModel(model_name, device="cpu", compute_type="int8")

    def transcribe(self, audio: np.ndarray, initial_prompt: str = "") -> str:
        if len(audio) == 0:
            return ""
        segments, _info = self.model.transcribe(
            audio,
            language=None,          # auto-detect (DE/EN in practice)
            initial_prompt=initial_prompt or None,
            vad_filter=True,
            beam_size=1,
        )
        return " ".join(s.text.strip() for s in segments).strip()
```

- [ ] **Step 2: Write benchmark script**

`scripts/benchmark_models.py`:

```python
"""Compare 'small' vs 'turbo' on a wav file: time and output.

Usage: python scripts/benchmark_models.py /tmp/flowlocal_check.wav
"""
import sys
import time
import wave

import numpy as np

from flowlocal.transcriber import Transcriber


def load_wav(path: str) -> np.ndarray:
    with wave.open(path, "rb") as w:
        assert w.getframerate() == 16000, "expected 16 kHz wav"
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32767.0


audio = load_wav(sys.argv[1])
print(f"audio: {len(audio)/16000:.1f}s\n")
for name in ["small", "turbo"]:
    t0 = time.time()
    tr = Transcriber(name)
    load_t = time.time() - t0
    t0 = time.time()
    text = tr.transcribe(audio)
    run_t = time.time() - t0
    print(f"[{name}] load={load_t:.1f}s transcribe={run_t:.1f}s\n  -> {text}\n")
```

- [ ] **Step 3: Verify manually (German + English)**

Record a German sample via `scripts/check_recorder.py` (speak German), then:
Run: `.venv/bin/python scripts/benchmark_models.py /tmp/flowlocal_check.wav`
Repeat with an English sample.
Expected: both models print a correct transcript; note the transcribe times. First run downloads models (small ~460 MB, turbo ~1.6 GB).

Record the measured times in the commit message — they decide the default model recommendation for the README (Task 9).

- [ ] **Step 4: Commit**

```bash
git add flowlocal/transcriber.py scripts/benchmark_models.py
git commit -m "feat: faster-whisper transcriber and model benchmark

Benchmark on i7-9750H (10s sample): small=Xs, turbo=Ys"
```

---

### Task 6: Injector

**Files:**
- Create: `flowlocal/injector.py`, `scripts/check_injector.py`

**Interfaces:**
- Produces: `inject(text: str) -> bool` — returns True if pasted, False if secure input blocked paste (text then stays in clipboard). Helpers: `get_clipboard() -> str | None`, `set_clipboard(text: str) -> None`, `secure_input_active() -> bool`

- [ ] **Step 1: Write implementation**

`flowlocal/injector.py`:

```python
"""Paste text into the frontmost app via clipboard + simulated Cmd-V."""
import ctypes
import time

import Quartz
from AppKit import NSPasteboard, NSPasteboardTypeString

_KEYCODE_V = 9
_carbon = ctypes.CDLL(
    "/System/Library/Frameworks/Carbon.framework/Carbon"
)


def get_clipboard() -> str | None:
    pb = NSPasteboard.generalPasteboard()
    return pb.stringForType_(NSPasteboardTypeString)


def set_clipboard(text: str) -> None:
    pb = NSPasteboard.generalPasteboard()
    pb.clearContents()
    pb.setString_forType_(text, NSPasteboardTypeString)


def secure_input_active() -> bool:
    """True when a secure field (e.g. password input) blocks synthetic events."""
    return bool(_carbon.IsSecureEventInputEnabled())


def _press_cmd_v() -> None:
    src = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
    down = Quartz.CGEventCreateKeyboardEvent(src, _KEYCODE_V, True)
    up = Quartz.CGEventCreateKeyboardEvent(src, _KEYCODE_V, False)
    Quartz.CGEventSetFlags(down, Quartz.kCGEventFlagMaskCommand)
    Quartz.CGEventSetFlags(up, Quartz.kCGEventFlagMaskCommand)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, down)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, up)


def inject(text: str) -> bool:
    old = get_clipboard()
    set_clipboard(text)
    if secure_input_active():
        return False  # user pastes manually; do NOT restore old clipboard
    time.sleep(0.1)   # let the pasteboard settle
    _press_cmd_v()
    time.sleep(0.3)   # let the target app read the pasteboard
    if old is not None:
        set_clipboard(old)
    return True
```

- [ ] **Step 2: Write manual check script**

`scripts/check_injector.py`:

```python
"""Manual check: 3s to focus a text field, then injects a marker string."""
import time

from flowlocal.injector import get_clipboard, inject

print("Focus a text field (e.g. Notes) within 3 seconds...")
old = get_clipboard()
time.sleep(3)
ok = inject("FlowLocal Injektions-Test äöüß ✓")
print(f"pasted={ok}")
time.sleep(0.5)
print(f"clipboard restored: {get_clipboard() == old}")
```

- [ ] **Step 3: Verify manually**

Run: `.venv/bin/python scripts/check_injector.py`, focus TextEdit/Notes.
Grant Accessibility permission when prompted (System Settings → Privacy & Security → Accessibility → enable the terminal app), then re-run.
Expected: marker string incl. umlauts appears in the text field, script prints `pasted=True` and `clipboard restored: True`.

- [ ] **Step 4: Commit**

```bash
git add flowlocal/injector.py scripts/check_injector.py
git commit -m "feat: clipboard-based text injection with secure-input guard"
```

---

### Task 7: HotkeyListener

**Files:**
- Create: `flowlocal/hotkey.py`, `scripts/check_hotkey.py`

**Interfaces:**
- Consumes: `Config.hotkey` string from Task 1
- Produces: class `HotkeyListener(key_name: str, on_press: Callable[[], None], on_release: Callable[[], None])` with `start() -> None`, `stop() -> None`. Valid `key_name` values: `"alt_r"`, `"cmd_r"`, `"ctrl_r"`, `"f13"` — anything else raises `ValueError` at construction.

- [ ] **Step 1: Write implementation**

`flowlocal/hotkey.py`:

```python
"""Global push-to-talk key via pynput: callback on hold, callback on release."""
from collections.abc import Callable

from pynput import keyboard

KEY_MAP = {
    "alt_r": keyboard.Key.alt_r,
    "cmd_r": keyboard.Key.cmd_r,
    "ctrl_r": keyboard.Key.ctrl_r,
    "f13": keyboard.Key.f13,
}


class HotkeyListener:
    def __init__(
        self,
        key_name: str,
        on_press: Callable[[], None],
        on_release: Callable[[], None],
    ) -> None:
        if key_name not in KEY_MAP:
            raise ValueError(
                f"unknown hotkey {key_name!r}, valid: {sorted(KEY_MAP)}"
            )
        self._key = KEY_MAP[key_name]
        self._on_press = on_press
        self._on_release = on_release
        self._down = False
        self._listener: keyboard.Listener | None = None

    def start(self) -> None:
        self._listener = keyboard.Listener(
            on_press=self._handle_press, on_release=self._handle_release
        )
        self._listener.start()

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None

    def _handle_press(self, key) -> None:
        if key == self._key and not self._down:
            self._down = True   # macOS auto-repeats key-down; fire once
            self._on_press()

    def _handle_release(self, key) -> None:
        if key == self._key and self._down:
            self._down = False
            self._on_release()
```

- [ ] **Step 2: Write manual check script**

`scripts/check_hotkey.py`:

```python
"""Manual check: hold/release right Option, watch the prints. Ctrl-C to quit."""
import time

from flowlocal.hotkey import HotkeyListener

listener = HotkeyListener(
    "alt_r",
    on_press=lambda: print("DOWN — recording would start"),
    on_release=lambda: print("UP — recording would stop"),
)
listener.start()
print("Hold and release RIGHT OPTION (⌥). Ctrl-C to quit.")
while True:
    time.sleep(1)
```

- [ ] **Step 3: Verify manually**

Run: `.venv/bin/python scripts/check_hotkey.py`
Hold right ⌥ for 2 seconds, release. Expected: exactly one `DOWN` and one `UP` (no repeats while holding). Left ⌥ must NOT trigger.

- [ ] **Step 4: Commit**

```bash
git add flowlocal/hotkey.py scripts/check_hotkey.py
git commit -m "feat: global push-to-talk hotkey listener"
```

---

### Task 8: Optional Ollama cleanup

**Files:**
- Create: `flowlocal/ollama_cleanup.py`
- Test: `tests/test_ollama_cleanup.py`

**Interfaces:**
- Consumes: `Config.ollama_enabled`, `Config.ollama_model`
- Produces: `cleanup(text: str, model: str, timeout: float = 30.0) -> str` — returns corrected text, or the input unchanged on ANY failure (Ollama down, timeout, empty response)

- [ ] **Step 1: Write the failing test**

`tests/test_ollama_cleanup.py`:

```python
from unittest.mock import patch

from flowlocal.ollama_cleanup import cleanup


def test_returns_input_when_ollama_unreachable():
    # No Ollama on this port — must fall back to input, not raise
    with patch("flowlocal.ollama_cleanup.OLLAMA_URL",
               "http://localhost:59999/api/generate"):
        assert cleanup("hallo welt", "qwen3:4b", timeout=1.0) == "hallo welt"


def test_returns_input_on_empty_response():
    with patch("flowlocal.ollama_cleanup._call_ollama", return_value=""):
        assert cleanup("hallo welt", "qwen3:4b") == "hallo welt"


def test_returns_model_output():
    with patch("flowlocal.ollama_cleanup._call_ollama",
               return_value="Hallo Welt, eigentlich 3."):
        assert cleanup("hallo welt zwei nein eigentlich drei",
                       "qwen3:4b") == "Hallo Welt, eigentlich 3."
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_ollama_cleanup.py -v`
Expected: FAIL with ImportError

- [ ] **Step 3: Write minimal implementation**

`flowlocal/ollama_cleanup.py`:

```python
"""Optional LLM cleanup via local Ollama. Fails open: input is returned unchanged."""
import json
import urllib.request

OLLAMA_URL = "http://localhost:11434/api/generate"

PROMPT = (
    "Du bist ein Diktat-Korrektor. Korrigiere im folgenden Diktat "
    "Selbstkorrekturen des Sprechers (z.B. \"zwei, nein, eigentlich drei\" "
    "wird zu \"drei\"). Ändere sonst nichts am Inhalt. Antworte in der "
    "Sprache des Diktats. Gib NUR den korrigierten Text zurück, ohne "
    "Erklärung.\n\nDiktat:\n"
)


def _call_ollama(text: str, model: str, timeout: float) -> str:
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(
            {"model": model, "prompt": PROMPT + text, "stream": False}
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())["response"].strip()


def cleanup(text: str, model: str, timeout: float = 30.0) -> str:
    try:
        result = _call_ollama(text, model, timeout)
        return result if result else text
    except Exception:
        return text
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_ollama_cleanup.py -v`
Expected: 3 PASSED

- [ ] **Step 5: Commit**

```bash
git add flowlocal/ollama_cleanup.py tests/test_ollama_cleanup.py
git commit -m "feat: optional ollama cleanup with fail-open fallback"
```

---

### Task 9: Menu bar app (wiring) + end-to-end

**Files:**
- Create: `flowlocal/app.py`, `flowlocal/__main__.py`, `README.md`

**Interfaces:**
- Consumes: everything from Tasks 1-8 with the exact signatures listed there
- Produces: `python -m flowlocal` starts the menu bar app

States shown as menu bar title: `🎤` idle, `🔴` recording, `⏳` processing, `…` model loading.

- [ ] **Step 1: Write the app**

`flowlocal/app.py`:

```python
"""FlowLocal menu bar app: wires hotkey → recorder → whisper → cleanup → paste."""
import subprocess
import threading

import rumps

from flowlocal import injector, ollama_cleanup
from flowlocal.config import CONFIG_DIR, load_config
from flowlocal.dictionary import build_initial_prompt, load_dictionary
from flowlocal.hotkey import HotkeyListener
from flowlocal.postprocess import postprocess
from flowlocal.recorder import Recorder, duration_s
from flowlocal.transcriber import Transcriber


def _notify(title: str, message: str) -> None:
    # rumps.notification needs an app bundle with Info.plist; osascript does not
    subprocess.run([
        "osascript", "-e",
        f'display notification "{message}" with title "{title}"',
    ])


class FlowLocalApp(rumps.App):
    def __init__(self) -> None:
        super().__init__("…", quit_button="Beenden")
        self.menu = ["Config öffnen", "Dictionary öffnen"]
        self.cfg = load_config()
        self.terms, self.replacements = load_dictionary()
        self.initial_prompt = build_initial_prompt(self.terms)
        self.recorder = Recorder()
        self.transcriber: Transcriber | None = None
        self._busy = False
        threading.Thread(target=self._load_model, daemon=True).start()
        self.hotkey = HotkeyListener(
            self.cfg.hotkey, self._on_key_down, self._on_key_up
        )
        self.hotkey.start()

    # --- model -------------------------------------------------------
    def _load_model(self) -> None:
        self.transcriber = Transcriber(self.cfg.model)
        self.title = "🎤"

    # --- hotkey callbacks (run on pynput thread) ----------------------
    def _on_key_down(self) -> None:
        if self.transcriber is None or self._busy:
            return
        self.title = "🔴"
        if self.cfg.sounds:
            subprocess.Popen(["afplay", "/System/Library/Sounds/Pop.aiff"])
        self.recorder.start()

    def _on_key_up(self) -> None:
        if self.transcriber is None or self._busy:
            return
        audio = self.recorder.stop()
        if self.cfg.sounds:
            subprocess.Popen(["afplay", "/System/Library/Sounds/Bottle.aiff"])
        if duration_s(audio) < self.cfg.min_duration_s:
            self.title = "🎤"
            return
        self._busy = True
        self.title = "⏳"
        threading.Thread(
            target=self._process, args=(audio,), daemon=True
        ).start()

    # --- pipeline ------------------------------------------------------
    def _process(self, audio) -> None:
        try:
            raw = self.transcriber.transcribe(audio, self.initial_prompt)
            text = postprocess(raw, self.replacements)
            if self.cfg.ollama_enabled and text:
                text = ollama_cleanup.cleanup(text, self.cfg.ollama_model)
            if text:
                pasted = injector.inject(text)
                if not pasted:
                    _notify(
                        "FlowLocal",
                        "Sicheres Feld — Text in Zwischenablage, ⌘V drücken.",
                    )
        except Exception as exc:  # never kill the app from the worker
            _notify("FlowLocal", f"Fehler: {exc}")
        finally:
            self._busy = False
            self.title = "🎤"

    # --- menu ------------------------------------------------------------
    @rumps.clicked("Config öffnen")
    def open_config(self, _) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        path = CONFIG_DIR / "config.toml"
        path.touch(exist_ok=True)
        subprocess.run(["open", "-t", str(path)])

    @rumps.clicked("Dictionary öffnen")
    def open_dictionary(self, _) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        path = CONFIG_DIR / "dictionary.txt"
        path.touch(exist_ok=True)
        subprocess.run(["open", "-t", str(path)])


def main() -> None:
    FlowLocalApp().run()
```

`flowlocal/__main__.py`:

```python
from flowlocal.app import main

main()
```

- [ ] **Step 2: Run unit suite (regression)**

Run: `.venv/bin/pytest -v`
Expected: all tests pass (app.py has no unit tests — it is pure wiring, verified end-to-end).

- [ ] **Step 3: End-to-end verification (the real test)**

Run: `.venv/bin/python -m flowlocal`

Checklist — ALL must pass before this task is done:
1. Menu bar shows `…` then `🎤` once the model is loaded
2. Focus Notes/TextEdit, hold right ⌥, speak German ("Das ist ein Test, ähm, mit Umlauten: schön."), release → cleaned text appears WITHOUT "ähm", with capitalization
3. Same with an English sentence
4. Tap right ⌥ for < 0.5 s → nothing is inserted
5. Add `testbegriff=FlowLocal` to dictionary via menu "Dictionary öffnen", restart app, dictate "testbegriff" → "FlowLocal" appears
6. Clipboard content from before dictation is restored after paste
7. Focus a password field, dictate → notification appears, text is in clipboard

- [ ] **Step 4: Write README**

`README.md`:

```markdown
# FlowLocal

Offline push-to-talk dictation for macOS (Intel). Hold right ⌥, speak
German or English, release — cleaned-up text is pasted into the active app.
Whisper (faster-whisper, CPU int8) + rule-based cleanup. No cloud.

## Setup

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python -m flowlocal

Grant Microphone + Accessibility permission to your terminal on first run.

## Config — ~/.config/flowlocal/config.toml

    hotkey = "alt_r"        # alt_r | cmd_r | ctrl_r | f13
    model = "small"         # small (fast) | turbo (better, slower)
    sounds = false
    ollama_enabled = false  # optional backtracking cleanup, adds latency
    ollama_model = "qwen3:4b"

## Dictionary — ~/.config/flowlocal/dictionary.txt

    Sveag              # term Whisper should know
    sfe ag=SVE AG      # replacement after transcription

## Benchmark models on your machine

    .venv/bin/python scripts/check_recorder.py
    .venv/bin/python scripts/benchmark_models.py /tmp/flowlocal_check.wav
```

Fill in the measured benchmark numbers from Task 5 as a note under "Config" (which model is recommended on this machine).

- [ ] **Step 5: Commit**

```bash
git add flowlocal/app.py flowlocal/__main__.py README.md
git commit -m "feat: menu bar app wiring all components, end-to-end verified"
```

---

## Verification against spec (run after Task 9)

- Hold-to-talk hotkey, configurable ✓ (Task 7, config Task 1)
- Offline DE/EN Whisper, auto-detect, int8 CPU ✓ (Task 5)
- Filler removal, replacements, capitalization ✓ (Task 3)
- Dictionary as initial_prompt + replacements ✓ (Tasks 2, 5, 9)
- Clipboard paste + restore + secure-field fallback ✓ (Task 6)
- Menu bar states, notifications, min-duration guard ✓ (Task 9)
- Optional Ollama flag, fail-open ✓ (Task 8)
- Model preloaded at start ✓ (Task 9, background thread)
