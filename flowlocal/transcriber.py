"""faster-whisper wrapper: CPU int8, DE/EN auto-detect oder gepinnt."""
import os

import numpy as np
from faster_whisper import WhisperModel


def resolve_language(language: str) -> str | None:
    """Map the config value to faster-whisper's language param ("auto" -> None)."""
    return None if language in ("auto", "") else language


def default_cpu_threads() -> int:
    """Physical cores (half the logical count) — CTranslate2's sweet spot."""
    return max(1, (os.cpu_count() or 2) // 2)


class Transcriber:
    def __init__(self, model_name: str = "small") -> None:
        # Downloads the model on first use (~/.cache/huggingface)
        self.model = WhisperModel(
            model_name, device="cpu", compute_type="int8",
            cpu_threads=default_cpu_threads(),
        )

    def warm_up(self) -> None:
        """Run a dummy inference so the first real dictation isn't slow."""
        silence = np.zeros(16000, dtype=np.float32)
        segments, _ = self.model.transcribe(
            silence, language="de", vad_filter=False, beam_size=1,
            condition_on_previous_text=False,
        )
        for _ in segments:  # generator must be consumed to run inference
            pass

    def transcribe(
        self, audio: np.ndarray, initial_prompt: str = "", language: str = "auto"
    ) -> tuple[str, str | None]:
        if len(audio) == 0:
            return "", None
        segments, info = self.model.transcribe(
            audio,
            language=resolve_language(language),
            initial_prompt=initial_prompt or None,
            vad_filter=True,
            beam_size=1,
            condition_on_previous_text=False,
        )
        text = " ".join(s.text.strip() for s in segments).strip()
        return text, info.language
