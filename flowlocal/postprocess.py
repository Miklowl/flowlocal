"""Rule-based cleanup of raw transcripts: fillers, replacements, normalization."""
import re

# Only unambiguous fillers. Never real words ("halt", "like", "also").
_COMMON = ["hmm", "hm", "mhm"]
FILLERS_DE = ["ähm", "ähh", "äh", "ehm", "öhm", *_COMMON]
FILLERS_EN = ["um", "uhm", "uh", "erm", *_COMMON]
# "um" is a German preposition — only treated as a filler in English text.
FILLERS_SAFE = ["ähm", "ähh", "äh", "ehm", "öhm", "uhm", "uh", "erm", *_COMMON]

_WORD = r"[\wäöüÄÖÜß]"


def _filler_re(fillers: list[str]) -> re.Pattern:
    return re.compile(
        r"(?<!" + _WORD + r")(?:" + "|".join(fillers) + r")(?!" + _WORD + r")[,.]?\s*",
        re.IGNORECASE,
    )


_FILLER_RE_DE = _filler_re(FILLERS_DE)
_FILLER_RE_EN = _filler_re(FILLERS_EN)
_FILLER_RE_SAFE = _filler_re(FILLERS_SAFE)


def remove_fillers(text: str, language: str | None = None) -> str:
    if language == "de":
        pattern = _FILLER_RE_DE
    elif language == "en":
        pattern = _FILLER_RE_EN
    else:
        pattern = _FILLER_RE_SAFE
    return pattern.sub("", text).strip(" ,")


def apply_replacements(text: str, replacements: dict[str, str]) -> str:
    for wrong, right in replacements.items():
        pattern = (
            r"(?<!" + _WORD + r")" + re.escape(wrong) + r"(?!" + _WORD + r")"
        )
        text = re.sub(pattern, lambda _m, r=right: r, text, flags=re.IGNORECASE)
    return text


def normalize(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.!?;:])", r"\1", text)
    text = re.sub(
        r"(^|[.!?]\s+)([a-zäöü])",
        lambda m: m.group(1) + m.group(2).upper(),
        text,
    )
    return text


def postprocess(
    text: str, replacements: dict[str, str], language: str | None = None
) -> str:
    if not text.strip():
        return ""
    return normalize(
        apply_replacements(remove_fillers(text, language), replacements)
    )
