# FlowLocal

Offline push-to-talk dictation for macOS. Hold right ⌥, speak
German or English, release — cleaned-up text is pasted into the active app.
Whisper + rule-based cleanup. No cloud.

On Apple Silicon the transcriber runs on the GPU — NVIDIA's Parakeet TDT via
[parakeet-mlx](https://pypi.org/project/parakeet-mlx/) or Whisper via
[mlx-whisper](https://pypi.org/project/mlx-whisper/) (both installed
automatically); on Intel Macs it falls back to faster-whisper (CPU int8).

## Setup

Requires Python from [python.org](https://www.python.org/downloads/)
(framework build — the Homebrew Python won't work for the app bundle).

    git clone <repo-url> && cd flowlocal
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    ./scripts/build_app.sh      # builds ~/Applications/FlowLocal.app
    ./scripts/install_agent.sh  # installs + starts the LaunchAgent (autostart)

On first start macOS asks for two permissions — allow both, then the
permission dialogs won't return:

1. **Bedienungshilfen** (dialog appears at startup) — needed for the hotkey
2. **Mikrofon** (dialog appears on your first dictation)

The 🎤 icon appears in the menu bar once the model is loaded (first run
downloads it, ~500 MB). Check `~/Library/Logs/flowlocal.log` if it doesn't.

### Why the app bundle?

launchd agents get their own TCC identity: permissions granted to your
terminal don't apply, and the bare framework Python has no
`NSMicrophoneUsageDescription`, so macOS silently records zeros instead of
prompting. `FlowLocal.app` wraps Python with a proper Info.plist.
Re-running `build_app.sh` re-signs the bundle — re-grant permissions after.

### Run in the foreground instead (development)

    .venv/bin/python -m flowlocal

Grant Microphone + Accessibility permission to your terminal in this case.

### Manage the agent

    launchctl kickstart -k gui/$(id -u)/com.kike.flowlocal   # restart
    launchctl bootout gui/$(id -u)/com.kike.flowlocal        # stop

## Config — ~/.config/flowlocal/config.toml

    hotkey = "alt_r"        # alt_r | cmd_r | ctrl_r | f13
    model = "small"         # parakeet (fastest) | small | turbo (best Whisper)
    language = "auto"       # auto | de | en — pins Whisper's detection (faster)
                            # and filler-word cleanup; switchable via the menu
                            # bar ("Sprache"). parakeet always auto-detects.
    mic_device = ""         # substring of an input device name (e.g. your
                            # headset); empty = system default
    sounds = false
    ollama_enabled = false  # optional backtracking cleanup, adds latency
    ollama_model = "qwen3:4b"

Measured on an M-series Mac with MLX (11.5 s sample): `parakeet` ≈ 0.15 s,
`small` ≈ 0.6 s, `turbo` (large-v3-turbo) ≈ 1.4 s. Recommendation on Apple
Silicon: `parakeet` — near-instant, 25 European languages. Caveat: the
dictionary's "known terms" hints only condition Whisper models; the
replacement rules work with every backend. On Intel (CPU fallback) use
`small` — `parakeet` needs Apple Silicon and degrades to `small` there.

## Dictionary — ~/.config/flowlocal/dictionary.txt

    Sveag              # term Whisper should know
    sfe ag=SVE AG      # replacement after transcription

## Benchmark models on your machine

    .venv/bin/python scripts/check_recorder.py
    .venv/bin/python scripts/benchmark_models.py /tmp/flowlocal_check.wav
