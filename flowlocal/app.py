"""FlowLocal menu bar app: wires hotkey → recorder → whisper → cleanup → paste."""
import subprocess
import threading
import traceback

import numpy as np
import rumps
from ApplicationServices import (
    AXIsProcessTrustedWithOptions,
    kAXTrustedCheckOptionPrompt,
)
from Foundation import NSOperationQueue

from flowlocal import injector, ollama_cleanup
from flowlocal.config import CONFIG_DIR, load_config, save_language
from flowlocal.dictionary import build_initial_prompt, load_dictionary
from flowlocal.hotkey import HotkeyListener
from flowlocal.postprocess import postprocess
from flowlocal.recorder import Recorder, duration_s
from flowlocal.transcriber import Transcriber


def _notify(title: str, message: str) -> None:
    # rumps.notification needs an app bundle with Info.plist; osascript does not
    def esc(s: str) -> str:
        return (
            s.replace("\n", " ")
            .replace("\\", "\\\\")
            .replace('"', '\\"')
        )

    subprocess.Popen([
        "osascript", "-e",
        f'display notification "{esc(message)}" with title "{esc(title)}"',
    ])


LANG_LABELS = {"auto": "Automatisch", "de": "Deutsch", "en": "Englisch"}


class FlowLocalApp(rumps.App):
    def __init__(self) -> None:
        super().__init__("…", quit_button="Beenden")
        self.cfg = load_config()
        self._lang_items: dict[str, rumps.MenuItem] = {}
        lang_menu = rumps.MenuItem("Sprache")
        for code, label in LANG_LABELS.items():
            item = rumps.MenuItem(label, callback=self._lang_callback(code))
            item.state = 1 if code == self.cfg.language else 0
            lang_menu.add(item)
            self._lang_items[code] = item
        self.menu = ["Config öffnen", "Dictionary öffnen", lang_menu]
        self.terms, self.replacements = load_dictionary()
        self.initial_prompt = build_initial_prompt(self.terms)
        self.recorder = Recorder(self.cfg.mic_device)
        self.transcriber: Transcriber | None = None
        self._busy = False
        threading.Thread(target=self._load_model, daemon=True).start()
        self.hotkey = HotkeyListener(
            self.cfg.hotkey, self._on_key_down, self._on_key_up
        )
        self.hotkey.start()

    # --- UI ------------------------------------------------------------
    def _set_title(self, value: str) -> None:
        # AppKit UI mutations must happen on the main thread
        NSOperationQueue.mainQueue().addOperationWithBlock_(
            lambda: setattr(self, "title", value)
        )

    # --- language ------------------------------------------------------
    def _lang_callback(self, code: str):
        def cb(_) -> None:
            self.cfg.language = code
            save_language(code)
            for c, item in self._lang_items.items():
                item.state = 1 if c == code else 0

        return cb

    # --- model -------------------------------------------------------
    def _load_model(self) -> None:
        try:
            self.transcriber = Transcriber(self.cfg.model)
            self.transcriber.warm_up()
        except Exception as exc:
            traceback.print_exc()
            self._set_title("⚠️")
            _notify("FlowLocal", f"Modell konnte nicht geladen werden: {exc}")
            return
        self._set_title("🎤")

    # --- hotkey callbacks (run on pynput thread) ----------------------
    def _on_key_down(self) -> None:
        if self.transcriber is None or self._busy:
            return
        self._set_title("🔴")
        if self.cfg.sounds:
            subprocess.Popen(["afplay", "/System/Library/Sounds/Pop.aiff"])
        try:
            self.recorder.start()
        except Exception as exc:
            self._set_title("🎤")
            _notify("FlowLocal", f"Mikrofon-Fehler: {exc}")

    def _on_key_up(self) -> None:
        if self.transcriber is None or self._busy:
            return
        try:
            audio = self.recorder.stop()
        except Exception as exc:
            self._set_title("🎤")
            _notify("FlowLocal", f"Mikrofon-Fehler: {exc}")
            return
        if self.cfg.sounds:
            subprocess.Popen(["afplay", "/System/Library/Sounds/Bottle.aiff"])
        if duration_s(audio) < self.cfg.min_duration_s:
            self._set_title("🎤")
            return
        self._busy = True
        self._set_title("⏳")
        threading.Thread(
            target=self._process, args=(audio,), daemon=True
        ).start()

    # --- pipeline ------------------------------------------------------
    def _process(self, audio) -> None:
        try:
            raw, lang = self.transcriber.transcribe(
                audio, self.initial_prompt, self.cfg.language
            )
            if not raw and duration_s(audio) > 1.0 and float(np.abs(audio).max()) < 1e-6:
                _notify(
                    "FlowLocal",
                    "Kein Audiosignal — Mikrofon-Berechtigung in den Systemeinstellungen prüfen.",
                )
            text = postprocess(raw, self.replacements, lang)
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
            traceback.print_exc()
            _notify("FlowLocal", f"Fehler: {exc}")
        finally:
            self._busy = False
            self._set_title("🎤")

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
    # Ask for Bedienungshilfen on first run; manual "+" entries often don't
    # match ad-hoc-signed bundles, the system prompt registers the right one.
    if not AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True}):
        _notify(
            "FlowLocal",
            "Bedienungshilfen fehlen — in den Systemeinstellungen aktivieren, "
            "sonst reagiert der Hotkey nicht.",
        )
    FlowLocalApp().run()
