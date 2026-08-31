# FlowLocal — Design Spec

**Date:** 2026-07-06
**Status:** Approved by Christopher

## Goal

Local rebuild of Wispr Flow's core dictation experience on an Intel Mac (i7-9750H, 32 GB RAM), fully offline. German and English only.

Core loop: hold hotkey → speak → release → cleaned-up text appears in the active text field of any app.

## Scope

**In scope:**
- Global push-to-talk hotkey (hold to record, release to transcribe)
- Offline speech-to-text via faster-whisper (CPU, int8), German + English with per-utterance auto-detect
- Rule-based post-processing: filler-word removal (DE/EN), whitespace/capitalization fixes
- Custom dictionary: terms fed to Whisper as initial_prompt, plus `wrong=right` replacement rules
- Text injection into the frontmost app via clipboard + simulated Cmd-V, with clipboard restore
- Menu bar app with state indicator (idle / recording / processing)
- Optional (config flag, default off): Ollama-based cleanup for backtracking corrections

**Out of scope (deliberately):**
- Snippets, app-aware tone/styles, command mode (voice-editing selected text)
- Cross-device sync, teams features, mobile
- Languages other than German and English
- Cloud APIs of any kind

## Constraints

- **Intel Mac**: no Apple Silicon acceleration (MLX/WhisperKit/Metal unavailable). Whisper runs CPU-only.
- **Expected latency**: ~2-5 s processing for a 10 s dictation, depending on model. Accepted trade-off for full offline operation.
- LLM post-processing adds 3-10 s on CPU — hence rule-based cleanup by default, Ollama optional.
- macOS permissions required once: Microphone + Accessibility (for event tap and Cmd-V injection).

## Architecture

Single Python process, menu bar app (rumps). Pipeline:

```
HotkeyListener → Recorder → Transcriber → PostProcessor → Injector
```

### Components

1. **HotkeyListener** — Quartz Event Tap. Default: hold right Option (⌥). Key configurable. (Fn key is not reliably interceptable on macOS.)
2. **Recorder** — sounddevice, 16 kHz mono, buffered in RAM. Recording starts on key-down, stops on key-up.
3. **Transcriber** — faster-whisper, int8 quantization, CPU. Model configurable in config (`small` vs. `large-v3-turbo`); both are benchmarked on the target machine during setup. Language auto-detect (DE/EN). Dictionary terms passed as `initial_prompt`. Model is preloaded at app start and kept warm in RAM (~1-2 GB for turbo int8).
4. **PostProcessor** — pure rules, no LLM latency:
   - Filler-word removal via word lists (DE: "ähm", "äh", "halt", "sozusagen", …; EN: "um", "uh", "like", …) with word-boundary matching
   - Replacement rules from dictionary (`wrong=right`)
   - Whitespace normalization, sentence-start capitalization
5. **Injector** — copy text to clipboard (NSPasteboard), simulate Cmd-V via CGEvent, then restore previous clipboard contents.
6. **Config** — `~/.config/flowlocal/config.toml` (hotkey, model, sounds, ollama flag) + `dictionary.txt` (one term per line, or `wrong=right`).
7. **Ollama cleanup (optional)** — config flag, default off. When on: transcript is sent to a local Ollama model for backtracking correction ("no, actually 3" replaces "2") and smarter cleanup.

### UX / Feedback

- Menu bar icon reflects state: idle / 🔴 recording / ⏳ processing
- Optional subtle start/stop sounds (config flag)
- Menu: open config, open dictionary, quit

### Error Handling

- Empty or too-short recording (< ~0.5 s) → inject nothing, return to idle silently
- No microphone permission → macOS notification with instructions
- Injection fails (secure input field) → text stays in clipboard, notification "press ⌘V to paste"
- Transcription error → notification, return to idle; app never crashes the event tap

## Testing

- pytest for PostProcessor (filler removal DE/EN, replacements, capitalization) and dictionary parsing
- Model benchmark script (`small` vs. `large-v3-turbo` on real DE/EN samples) run once during setup
- Manual end-to-end: dictate into Notes, Mail, browser; verify clipboard restore; verify secure-field fallback
- Done means: a real German and a real English dictation land correctly in a real app

## Project Location

`~/Projects/flowlocal`, own git repository.
