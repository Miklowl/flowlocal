from unittest.mock import patch

from flowlocal.app import _notify


def test_notify_escapes_quotes_and_backslashes():
    with patch("flowlocal.app.subprocess.Popen") as popen:
        _notify("FlowLocal", 'Fehler: File "test" not found: C:\\x')
        script = popen.call_args[0][0][2]
        assert '\\"test\\"' in script
        assert "C:\\\\x" in script
        assert script.startswith("display notification ")
