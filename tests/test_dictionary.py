from pathlib import Path

from flowlocal.dictionary import build_initial_prompt, load_dictionary


def test_missing_file_gives_empty(tmp_path: Path):
    terms, repl = load_dictionary(tmp_path / "nope.txt")
    assert terms == []
    assert repl == {}


def test_parses_terms_and_replacements(tmp_path: Path):
    p = tmp_path / "dictionary.txt"
    p.write_text(
        "# my terms\n"
        "Sveag\n"
        "\n"
        "sfe ag=SVE AG\n"
        "Obsidian\n"
    )
    terms, repl = load_dictionary(p)
    assert terms == ["Sveag", "SVE AG", "Obsidian"]
    assert repl == {"sfe ag": "SVE AG"}


def test_initial_prompt():
    assert build_initial_prompt([]) == ""
    assert build_initial_prompt(["Sveag", "SVE AG"]) == "Sveag, SVE AG"
