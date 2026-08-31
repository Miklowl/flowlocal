"""Microphone capture: 16 kHz mono float32, buffered in RAM."""
import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16000


def duration_s(audio: np.ndarray) -> float:
    return len(audio) / SAMPLE_RATE


def _find_input_device(name_substr: str) -> int | None:
    if not name_substr:
        return None
    name_substr = name_substr.lower()
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0 and name_substr in d["name"].lower():
            return i
    return None


class Recorder:
    def __init__(self, device_name: str = "") -> None:
        self._chunks: list[np.ndarray] = []
        self._stream: sd.InputStream | None = None
        self._device_name = device_name

    def start(self) -> None:
        if self._stream is not None:
            return  # already recording
        self._chunks = []
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="float32",
            device=_find_input_device(self._device_name),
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
