"""Whisper wrapper: mlx-whisper (Apple-Silicon GPU) with faster-whisper CPU fallback."""
import os
from importlib.util import find_spec

import numpy as np

# Config keeps the short names; MLX loads models from the HuggingFace hub.
MLX_MODELS = {
    "small": "mlx-community/whisper-small-mlx",
    "turbo": "mlx-community/whisper-large-v3-turbo",
}


def resolve_language(language: str) -> str | None:
    """Map the config value to whisper's language param ("auto" -> None)."""
    return None if language in ("auto", "") else language


def default_cpu_threads() -> int:
    """Physical cores (half the logical count) — CTranslate2's sweet spot."""
    return max(1, (os.cpu_count() or 2) // 2)


def mlx_available() -> bool:
    """Cheap check only — the heavy import happens in the model-load thread."""
    return find_spec("mlx_whisper") is not None


class Transcriber:
    def __init__(self, model_name: str = "small") -> None:
        # Downloads the model on first use (~/.cache/huggingface)
        self._use_mlx = mlx_available()
        if self._use_mlx:
            import mlx_whisper

            self._mlx = mlx_whisper
            self._repo = MLX_MODELS.get(model_name, model_name)
        else:
            from faster_whisper import WhisperModel

            self.model = WhisperModel(
                model_name, device="cpu", compute_type="int8",
                cpu_threads=default_cpu_threads(),
            )

    def warm_up(self) -> None:
        """Run a dummy inference so the first real dictation isn't slow."""
        silence = np.zeros(16000, dtype=np.float32)
        if self._use_mlx:
            # Also triggers the model download/load on first run.
            self._mlx.transcribe(
                silence, path_or_hf_repo=self._repo, language="de",
                condition_on_previous_text=False, verbose=None,
            )
            return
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
        if self._use_mlx:
            result = self._mlx.transcribe(
                audio,
                path_or_hf_repo=self._repo,
                language=resolve_language(language),
                initial_prompt=initial_prompt or None,
                condition_on_previous_text=False,
                verbose=None,
            )
            return result["text"].strip(), result.get("language")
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
