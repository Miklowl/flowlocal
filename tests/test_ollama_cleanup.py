from unittest.mock import patch

from flowlocal.ollama_cleanup import cleanup


def test_returns_input_when_ollama_unreachable():
    # No Ollama on this port — must fall back to input, not raise
    with patch("flowlocal.ollama_cleanup.OLLAMA_URL",
               "http://localhost:59999/api/generate"):
        assert cleanup("hallo welt", "qwen3:4b", timeout=1.0) == "hallo welt"


def test_returns_input_on_empty_response():
    with patch("flowlocal.ollama_cleanup._call_ollama", return_value=""):
        assert cleanup("hallo welt", "qwen3:4b") == "hallo welt"


def test_returns_model_output():
    with patch("flowlocal.ollama_cleanup._call_ollama",
               return_value="Hallo Welt, eigentlich 3."):
        assert cleanup("hallo welt zwei nein eigentlich drei",
                       "qwen3:4b") == "Hallo Welt, eigentlich 3."
