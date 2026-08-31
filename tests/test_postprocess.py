from flowlocal.postprocess import postprocess, remove_fillers


def test_removes_german_fillers():
    assert remove_fillers("Ähm, ich wollte äh sagen") == "ich wollte sagen"


def test_removes_english_fillers():
    assert (
        remove_fillers("Um, I think, uh, we should go", language="en")
        == "I think, we should go"
    )


def test_um_preserved_in_german():
    assert (
        remove_fillers("wir treffen uns um drei Uhr", language="de")
        == "wir treffen uns um drei Uhr"
    )
    assert (
        postprocess("ich rufe an, um das zu klären", {}, language="de")
        == "Ich rufe an, um das zu klären"
    )


def test_um_preserved_when_language_unknown():
    assert "um" in remove_fillers("wir treffen uns um drei Uhr")


def test_aehm_removed_in_german():
    assert (
        remove_fillers("Ähm, ich wollte äh sagen", language="de")
        == "ich wollte sagen"
    )


def test_keeps_real_words():
    # "halt" and "like" are real words and must survive
    assert "halt" in remove_fillers("halt die Klappe")
    assert "like" in remove_fillers("I like this")


def test_filler_inside_word_untouched():
    assert remove_fillers("Umbau der Zähmung") == "Umbau der Zähmung"


def test_replacements_case_insensitive():
    out = postprocess("wir nutzen sfe ag heute", {"sfe ag": "SVE AG"})
    assert "SVE AG" in out


def test_normalize_spacing_and_caps():
    out = postprocess("hallo  welt . wie geht es ?  ähm gut", {})
    assert out == "Hallo welt. Wie geht es? Gut"


def test_empty_input():
    assert postprocess("", {}) == ""


def test_replacement_value_with_backslash():
    out = postprocess("der pfad ist backslash test", {"backslash test": r"C:\temp"})
    assert r"C:\temp" in out


def test_replacement_respects_word_boundaries():
    out = postprocess("meine mail an dich", {"ai": "AI"})
    assert "mail" in out
    assert "mAIl" not in out
