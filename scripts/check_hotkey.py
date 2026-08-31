"""Manual check: hold/release right Option, watch the prints. Ctrl-C to quit."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flowlocal.hotkey import HotkeyListener

listener = HotkeyListener(
    "alt_r",
    on_press=lambda: print("DOWN — recording would start"),
    on_release=lambda: print("UP — recording would stop"),
)
listener.start()
print("Hold and release RIGHT OPTION (⌥). Ctrl-C to quit.")
while True:
    time.sleep(1)
