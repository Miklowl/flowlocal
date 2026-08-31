"""Global push-to-talk key via pynput: callback on hold, callback on release."""
import traceback
from collections.abc import Callable

from pynput import keyboard

KEY_MAP = {
    "alt_r": keyboard.Key.alt_r,
    "cmd_r": keyboard.Key.cmd_r,
    "ctrl_r": keyboard.Key.ctrl_r,
    "f13": keyboard.Key.f13,
}


class HotkeyListener:
    def __init__(
        self,
        key_name: str,
        on_press: Callable[[], None],
        on_release: Callable[[], None],
    ) -> None:
        if key_name not in KEY_MAP:
            raise ValueError(
                f"unknown hotkey {key_name!r}, valid: {sorted(KEY_MAP)}"
            )
        self._key = KEY_MAP[key_name]
        self._on_press = on_press
        self._on_release = on_release
        self._down = False
        self._listener: keyboard.Listener | None = None

    def start(self) -> None:
        self._listener = keyboard.Listener(
            on_press=self._handle_press, on_release=self._handle_release
        )
        self._listener.start()

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None

    def _handle_press(self, key) -> None:
        if key == self._key and not self._down:
            self._down = True   # macOS auto-repeats key-down; fire once
            try:
                self._on_press()
            except Exception:
                traceback.print_exc()  # never kill the listener thread

    def _handle_release(self, key) -> None:
        if key == self._key and self._down:
            self._down = False
            try:
                self._on_release()
            except Exception:
                traceback.print_exc()  # never kill the listener thread
