"""Transcription backends, fastest available first:

- parakeet  — NVIDIA Parakeet TDT via parakeet-mlx (Apple-Silicon GPU, fastest)
- small/turbo — Whisper via mlx-whisper (Apple-Silicon GPU)
- fallback  — faster-whisper (CPU int8) when MLX isn't available (Intel Macs)
"""
import os
from importlib.util import find_spec

import numpy as np

SAMPLE_RATE = 16000

# Config keeps the short names; MLX loads models from the HuggingFace hub.
MLX_MODELS = {
    "small": "mlx-community/whisper-small-mlx",
    "turbo": "mlx-community/whisper-large-v3-turbo",
}
PARAKEET_MODELS = {
    "parakeet": "mlx-community/parakeet-tdt-0.6b-v3",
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


def parakeet_available() -> bool:
    return find_spec("parakeet_mlx") is not None


def is_parakeet(model_name: str) -> bool:
    return "parakeet" in model_name.lower()


class Transcriber:
    def __init__(self, model_name: str = "small") -> None:
        # Downloads the model on first use (~/.cache/huggingface)
        if is_parakeet(model_name) and parakeet_available():
            from concurrent.futures import ThreadPoolExecutor

            from parakeet_mlx import from_pretrained

            self._backend = "parakeet"
            # MLX state is bound to the thread it was created on — calling
            # generate from another thread fails with "There is no Stream(cpu,
            # 1) in current thread". Pin load and inference to one thread.
            self._exec = ThreadPoolExecutor(max_workers=1)
            self._parakeet = self._exec.submit(
                from_pretrained, PARAKEET_MODELS.get(model_name, model_name)
            ).result()
            return
        if is_parakeet(model_name):
            model_name = "small"  # parakeet needs Apple Silicon — degrade gracefully
        if mlx_available():
            import mlx_whisper

            self._backend = "mlx"
            self._mlx = mlx_whisper
            self._repo = MLX_MODELS.get(model_name, model_name)
            return
        from faster_whisper import WhisperModel

        self._backend = "cpu"
        self.model = WhisperModel(
            model_name, device="cpu", compute_type="int8",
            cpu_threads=default_cpu_threads(),
        )

    def _parakeet_generate(self, audio: np.ndarray):
        """Feed the buffer directly (mel → generate) — parakeet-mlx's own
        transcribe() only takes file paths and shells out to ffmpeg, which
        isn't on the LaunchAgent's minimal PATH. Runs on the pinned thread."""

        def run():
            import mlx.core as mx
            from parakeet_mlx.audio import get_logmel

            mel = get_logmel(mx.array(audio), self._parakeet.preprocessor_config)
            return self._parakeet.generate(mel)[0]

        return self._exec.submit(run).result()

    def warm_up(self) -> None:
        """Run a dummy inference so the first real dictation isn't slow."""
        silence = np.zeros(SAMPLE_RATE, dtype=np.float32)
        if self._backend == "parakeet":
            self._parakeet_generate(silence)
            return
        if self._backend == "mlx":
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
        if self._backend == "parakeet":
            # Parakeet auto-detects but doesn't report the language, and has no
            # prompt conditioning — dictionary hints only work with Whisper.
            result = self._parakeet_generate(audio)
            return result.text.strip(), resolve_language(language)
        if self._backend == "mlx":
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
