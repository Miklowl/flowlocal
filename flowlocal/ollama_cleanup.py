"""Optional LLM cleanup via local Ollama. Fails open: input is returned unchanged."""
import json
import sys
import urllib.request

OLLAMA_URL = "http://localhost:11434/api/generate"

PROMPT = (
    "Du bist ein Diktat-Korrektor. Korrigiere im folgenden Diktat "
    "Selbstkorrekturen des Sprechers (z.B. \"zwei, nein, eigentlich drei\" "
    "wird zu \"drei\"). Ändere sonst nichts am Inhalt. Antworte in der "
    "Sprache des Diktats. Gib NUR den korrigierten Text zurück, ohne "
    "Erklärung.\n\nDiktat:\n"
)


def _call_ollama(text: str, model: str, timeout: float) -> str:
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(
            {"model": model, "prompt": PROMPT + text, "stream": False}
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())["response"].strip()


def cleanup(text: str, model: str, timeout: float = 30.0) -> str:
    try:
        result = _call_ollama(text, model, timeout)
        return result if result else text
    except Exception as exc:
        print(f"[flowlocal] ollama cleanup failed: {exc}", file=sys.stderr)
        return text
