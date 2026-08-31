"""Manual check: records 3 seconds, prints stats, writes /tmp/flowlocal_check.wav."""
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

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
