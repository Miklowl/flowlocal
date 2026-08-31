"""Manual check: 3s to focus a text field, then injects a marker string."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import time

from flowlocal.injector import get_clipboard, inject

print("Focus a text field (e.g. Notes) within 3 seconds...")
old = get_clipboard()
time.sleep(3)
ok = inject("FlowLocal Injektions-Test äöüß ✓")
print(f"pasted={ok}")
time.sleep(0.5)
print(f"clipboard restored: {get_clipboard() == old}")
