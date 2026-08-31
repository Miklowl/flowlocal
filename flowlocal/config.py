"""Load user config from ~/.config/flowlocal/config.toml."""
import re
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "flowlocal"


@dataclass
class Config:
    hotkey: str = "alt_r"
    model: str = "small"
    language: str = "auto"  # auto | de | en
    mic_device: str = ""  # substring match against input device name; empty = system default
    sounds: bool = False
    ollama_enabled: bool = False
    ollama_model: str = "qwen3:4b"
    min_duration_s: float = 0.5


def load_config(path: Path | None = None) -> Config:
    if path is None:
        path = CONFIG_DIR / "config.toml"
    if not path.exists():
        return Config()
    data = tomllib.loads(path.read_text())
    known = {f.name for f in fields(Config)}
    return Config(**{k: v for k, v in data.items() if k in known})


def save_language(language: str, path: Path | None = None) -> None:
    """Persist the language choice, keeping all other lines untouched."""
    if path is None:
        path = CONFIG_DIR / "config.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = path.read_text().splitlines() if path.exists() else []
    lines = [l for l in lines if not re.match(r"\s*language\s*=", l)]
    lines.append(f'language = "{language}"')
    path.write_text("\n".join(lines) + "\n")
