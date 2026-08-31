"""Compare 'small' vs 'turbo' on a wav file: time and output.

Usage: python scripts/benchmark_models.py /tmp/flowlocal_check.wav
"""
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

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
    text, lang = tr.transcribe(audio)
    run_t = time.time() - t0
    print(
        f"[{name}] load={load_t:.1f}s transcribe={run_t:.1f}s lang={lang}\n  -> {text}\n"
    )
