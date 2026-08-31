# FlowLocal

Offline push-to-talk dictation for macOS. Hold right ⌥, speak
German or English, release — cleaned-up text is pasted into the active app.
Whisper (faster-whisper, CPU int8) + rule-based cleanup. No cloud.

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
    model = "small"         # small (fast) | turbo (better, slower)
    language = "auto"       # auto | de | en — pinning skips detection (~2x faster);
                            # also switchable via the menu bar ("Sprache")
    sounds = false
    ollama_enabled = false  # optional backtracking cleanup, adds latency
    ollama_model = "qwen3:4b"

Measured on this machine (~4 s sample): `small` ≈ 2 s model load, 3.5-4 s
transcribe. `turbo` ≈ 7 s model load, 15-22 s transcribe. Recommendation:
keep `small` as the default — use `turbo` only if you accept the wait.

## Dictionary — ~/.config/flowlocal/dictionary.txt

    Sveag              # term Whisper should know
    sfe ag=SVE AG      # replacement after transcription

## Benchmark models on your machine

    .venv/bin/python scripts/check_recorder.py
    .venv/bin/python scripts/benchmark_models.py /tmp/flowlocal_check.wav
