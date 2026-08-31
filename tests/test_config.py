from pathlib import Path

from flowlocal.config import Config, load_config, save_language


def test_defaults_when_no_file(tmp_path: Path):
    cfg = load_config(tmp_path / "nonexistent.toml")
    assert cfg.hotkey == "alt_r"
    assert cfg.model == "small"
    assert cfg.sounds is False
    assert cfg.ollama_enabled is False
    assert cfg.min_duration_s == 0.5
    assert cfg.language == "auto"


def test_loads_language_from_toml(tmp_path: Path):
    p = tmp_path / "config.toml"
    p.write_text('language = "de"\n')
    cfg = load_config(p)
    assert cfg.language == "de"


def test_save_language_creates_file(tmp_path: Path):
    p = tmp_path / "config.toml"
    save_language("de", p)
    assert load_config(p).language == "de"


def test_save_language_preserves_other_keys(tmp_path: Path):
    p = tmp_path / "config.toml"
    p.write_text('hotkey = "cmd_r"\nlanguage = "en"\nsounds = true\n')
    save_language("de", p)
    cfg = load_config(p)
    assert cfg.language == "de"
    assert cfg.hotkey == "cmd_r"
    assert cfg.sounds is True
    # no duplicate language lines
    assert p.read_text().count("language") == 1


def test_loads_values_from_toml(tmp_path: Path):
    p = tmp_path / "config.toml"
    p.write_text('hotkey = "cmd_r"\nmodel = "turbo"\nsounds = true\n')
    cfg = load_config(p)
    assert cfg.hotkey == "cmd_r"
    assert cfg.model == "turbo"
    assert cfg.sounds is True
    # unspecified keys keep defaults
    assert cfg.ollama_enabled is False


def test_ignores_unknown_keys(tmp_path: Path):
    p = tmp_path / "config.toml"
    p.write_text('hotkey = "alt_r"\nbogus_key = 42\n')
    cfg = load_config(p)  # must not raise
    assert cfg.hotkey == "alt_r"
