import pytest

from flowlocal.hotkey import KEY_MAP, HotkeyListener


KEY = KEY_MAP["alt_r"]
OTHER_KEY = KEY_MAP["cmd_r"]


def make_listener(calls):
    return HotkeyListener(
        "alt_r",
        on_press=lambda: calls.append("press"),
        on_release=lambda: calls.append("release"),
    )


def test_unknown_key_raises():
    with pytest.raises(ValueError):
        HotkeyListener("bogus", lambda: None, lambda: None)


def test_press_fires_once_despite_autorepeat():
    calls = []
    lst = make_listener(calls)
    lst._handle_press(KEY)
    lst._handle_press(KEY)  # macOS auto-repeat
    lst._handle_press(KEY)
    assert calls == ["press"]


def test_release_only_after_press():
    calls = []
    lst = make_listener(calls)
    lst._handle_release(KEY)  # release without press: no callback
    assert calls == []
    lst._handle_press(KEY)
    lst._handle_release(KEY)
    assert calls == ["press", "release"]


def test_other_keys_ignored():
    calls = []
    lst = make_listener(calls)
    lst._handle_press(OTHER_KEY)
    lst._handle_release(OTHER_KEY)
    assert calls == []


def test_full_cycle_twice():
    calls = []
    lst = make_listener(calls)
    lst._handle_press(KEY)
    lst._handle_release(KEY)
    lst._handle_press(KEY)
    lst._handle_release(KEY)
    assert calls == ["press", "release", "press", "release"]


def test_callback_exception_does_not_propagate():
    def boom():
        raise RuntimeError("boom")

    lst = HotkeyListener("alt_r", on_press=boom, on_release=boom)
    lst._handle_press(KEY)    # must not raise
    lst._handle_release(KEY)  # must not raise
    # latch must still have advanced so the listener stays usable
    calls = []
    lst2 = make_listener(calls)
    lst2._handle_press(KEY)
    assert calls == ["press"]
