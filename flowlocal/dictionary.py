"""Custom terms and replacement rules from ~/.config/flowlocal/dictionary.txt."""
from pathlib import Path

from flowlocal.config import CONFIG_DIR


def load_dictionary(path: Path | None = None) -> tuple[list[str], dict[str, str]]:
    if path is None:
        path = CONFIG_DIR / "dictionary.txt"
    terms: list[str] = []
    replacements: dict[str, str] = {}
    if not path.exists():
        return terms, replacements
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            wrong, right = line.split("=", 1)
            replacements[wrong.strip()] = right.strip()
            terms.append(right.strip())
        else:
            terms.append(line)
    return terms, replacements


def build_initial_prompt(terms: list[str]) -> str:
    return ", ".join(terms)
