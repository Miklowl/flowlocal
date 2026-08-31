"""Paste text into the frontmost app via clipboard + simulated Cmd-V."""
import ctypes
import time

import Quartz
from AppKit import NSPasteboard, NSPasteboardTypeString

_KEYCODE_V = 9
_carbon = ctypes.CDLL(
    "/System/Library/Frameworks/Carbon.framework/Carbon"
)


def get_clipboard() -> str | None:
    pb = NSPasteboard.generalPasteboard()
    return pb.stringForType_(NSPasteboardTypeString)


def set_clipboard(text: str) -> None:
    pb = NSPasteboard.generalPasteboard()
    pb.clearContents()
    pb.setString_forType_(text, NSPasteboardTypeString)


def secure_input_active() -> bool:
    """True when a secure field (e.g. password input) blocks synthetic events."""
    return bool(_carbon.IsSecureEventInputEnabled())


def _press_cmd_v() -> None:
    src = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
    down = Quartz.CGEventCreateKeyboardEvent(src, _KEYCODE_V, True)
    up = Quartz.CGEventCreateKeyboardEvent(src, _KEYCODE_V, False)
    Quartz.CGEventSetFlags(down, Quartz.kCGEventFlagMaskCommand)
    Quartz.CGEventSetFlags(up, Quartz.kCGEventFlagMaskCommand)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, down)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, up)


def inject(text: str) -> bool:
    old = get_clipboard()
    set_clipboard(text)
    if secure_input_active():
        return False  # user pastes manually; do NOT restore old clipboard
    time.sleep(0.05)  # let the pasteboard settle
    _press_cmd_v()
    time.sleep(0.1)   # let the target app read the pasteboard
    if old is not None:
        set_clipboard(old)
    return True
