import re

_FOLD = str.maketrans(
    {
        "ä": "a",
        "ö": "o",
        "ü": "u",
        "ß": "ss",
        ",": ".",
        "—": "-",
        "–": "-",
        "‘": "'",
        "’": "'",
        "“": '"',
        "”": '"',
        "…": "...",
    }
)
_DIGRAPHS = (("ae", "a"), ("oe", "o"), ("ue", "u"))


def normalize(text: str) -> str:
    folded = text.lower().translate(_FOLD)
    for digraph, vowel in _DIGRAPHS:
        folded = folded.replace(digraph, vowel)
    return re.sub(r"\s+", " ", folded).strip()


def compact(text: str) -> str:
    return normalize(text).replace(" ", "")


def contains(haystack: str, needle: str) -> bool:
    target = compact(needle)
    return bool(target) and target in compact(haystack)


def words(text: str) -> set[str]:
    return set(re.findall(r"\w+", normalize(text)))
