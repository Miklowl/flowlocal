from flowlocal.transcriber import default_cpu_threads, resolve_language


def test_resolve_language_auto_means_detection():
    assert resolve_language("auto") is None
    assert resolve_language("") is None


def test_resolve_language_pins_code():
    assert resolve_language("de") == "de"
    assert resolve_language("en") == "en"


def test_default_cpu_threads_uses_physical_cores():
    n = default_cpu_threads()
    assert n >= 1
    import os

    assert n == max(1, (os.cpu_count() or 2) // 2)
