import re

from extractor.text import compact, contains, normalize

_NEGATION = re.compile(r"\b(?:kein|keine|keinen|keiner|keines|ohne|nicht)\s+(\w+)", re.IGNORECASE)
_HEDGE = re.compile(
    r"V\.\s?a\.|nicht gesichert|unklar|fraglich|unleserlich|unvollst\w*|verifiziert werden"
    r"|liegt noch nicht vor|\S+\?|\w+\.\.\.",
    re.IGNORECASE,
)
_QUESTIONED_NUMBER = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:mg|g|µg|mcg|ml|ie)?\s*\?", re.IGNORECASE)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}\.\d{1,2}\.(?:\d{2,4}\b)?")
_YEARLESS_DATE = re.compile(r"\b\d{1,2}\.\d{1,2}\.(?!\d)")
_RELATIVE_DATE = re.compile(
    r"\b(?:kommend|nächst|naechst|übernächst|uebernaechst)\w*\s+"
    r"(?:woche|monat|montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag)\b"
    r"|\b(?:übermorgen|uebermorgen|morgen)\b",
    re.IGNORECASE,
)
_STATUS_CUES = {
    "active": ("eingenommen", "nimmt", "bisher", "b. bed", "bei bedarf", "regelmäßig", "dauermedikation", "weiterhin"),
    "stopped": ("abgesetzt", "gestoppt", "beendet", "abgebrochen"),
    "prescribed": ("rezept", "verordnet", "verschrieben", "rezeptiert", "angesetzt"),
}


def mentions(text: str, value: str) -> bool:
    target = compact(value)
    if not target:
        return False
    left = r"(?<![\d.])" if target[0].isdigit() else ""
    right = r"(?!\d)" if target[-1].isdigit() else ""
    return re.search(left + re.escape(target) + right, compact(text)) is not None


def negated_terms(text: str) -> set[str]:
    return {normalize(match.group(1)) for match in _NEGATION.finditer(text)}


def hedges(text: str) -> list[str]:
    return [match.group(0) for match in _HEDGE.finditer(text)]


def questioned_numbers(text: str) -> set[str]:
    return {compact(match.group(1)) for match in _QUESTIONED_NUMBER.finditer(text)}


def numbers(text: str) -> set[str]:
    return {compact(number) for number in _NUMBER.findall(text)}


def dates(text: str) -> list[str]:
    return _DATE.findall(text)


def yearless_dates(text: str) -> list[str]:
    return _YEARLESS_DATE.findall(text)


def relative_dates(text: str) -> list[str]:
    return [match.group(0) for match in _RELATIVE_DATE.finditer(text)]


def supports_status(evidence: str, status: str) -> bool:
    required = _STATUS_CUES.get(status)
    return required is None or any(contains(evidence, cue) for cue in required)
