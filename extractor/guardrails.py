from collections.abc import Callable, Iterable

from extractor import cues
from extractor.schema import EvidencedExtraction, Flag, FlagCode
from extractor.text import contains, words

Guardrail = Callable[[EvidencedExtraction, str], list[str]]

FINDING_FIELDS = ("symptoms", "allergies_or_warnings", "follow_up_actions")


def _intervene(extraction: EvidencedExtraction, text: str, evidence: str = "") -> str:
    extraction.uncertainty_flags.append(Flag(code=FlagCode.GUARDRAIL, text=text, evidence=evidence))
    return text


def ground_evidence(extraction: EvidencedExtraction, note: str) -> list[str]:
    actions = []
    for field in (*FINDING_FIELDS, "medications"):
        kept = []
        for item in getattr(extraction, field):
            if contains(note, item.evidence):
                kept.append(item)
            else:
                actions.append(_intervene(extraction, f"Removed {field} item '{item.label}': its evidence is not in the note"))
        setattr(extraction, field, kept)
    return actions


def ground_medication_names(extraction: EvidencedExtraction, note: str) -> list[str]:
    actions = []
    for medication in extraction.medications:
        if not contains(note, medication.name):
            message = f"Medication name '{medication.name}' is not written in the note; status set to uncertain"
            actions.append(_intervene(extraction, message, medication.evidence))
            medication.status = "uncertain"
    return actions


def ground_doses(extraction: EvidencedExtraction, note: str) -> list[str]:
    questioned = cues.questioned_numbers(note)
    actions = []
    for medication in extraction.medications:
        if medication.dose is None:
            continue
        if not cues.mentions(medication.evidence, medication.dose):
            reason = "is not in its evidence quote"
        elif cues.numbers(medication.dose) & questioned:
            reason = "is marked with '?' in the note"
        else:
            continue
        actions.append(_intervene(extraction, f"Dose '{medication.dose}' for {medication.name} {reason}; set to null", medication.evidence))
        medication.dose = None
    return actions


def ground_dates(extraction: EvidencedExtraction, note: str) -> list[str]:
    items = [item for field in FINDING_FIELDS for item in getattr(extraction, field)] + list(extraction.uncertainty_flags)
    actions = []
    for item in items:
        for date in cues.dates(item.text):
            if not cues.mentions(note, date):
                item.text = item.text.replace(date, "[unverified date removed]")
                actions.append(_intervene(extraction, f"Date '{date}' is not in the note; removed", item.evidence))
    return actions


def drop_negated_symptoms(extraction: EvidencedExtraction, note: str) -> list[str]:
    negated = cues.negated_terms(note)
    kept, actions = [], []
    for symptom in extraction.symptoms:
        if words(symptom.text) & negated:
            actions.append(_intervene(extraction, f"Removed symptom '{symptom.text}': it is negated in the note", symptom.evidence))
        else:
            kept.append(symptom)
    extraction.symptoms = kept
    return actions


def require_status_cue(extraction: EvidencedExtraction, _note: str) -> list[str]:
    actions = []
    for medication in extraction.medications:
        if not cues.supports_status(medication.evidence, medication.status):
            message = f"Status '{medication.status}' for {medication.name} has no supporting wording; set to uncertain"
            actions.append(_intervene(extraction, message, medication.evidence))
            medication.status = "uncertain"
    return actions


def _flag_uncovered(extraction: EvidencedExtraction, markers: Iterable[str], message: str) -> list[str]:
    actions = []
    for marker in markers:
        if not any(contains(flag.evidence, marker) for flag in extraction.uncertainty_flags):
            actions.append(_intervene(extraction, message.format(marker=marker), marker))
    return actions


def flag_unaddressed_hedges(extraction: EvidencedExtraction, note: str) -> list[str]:
    return _flag_uncovered(extraction, cues.hedges(note), "Uncertainty marker '{marker}' was not flagged; needs doctor verification")


def flag_relative_dates(extraction: EvidencedExtraction, note: str) -> list[str]:
    return _flag_uncovered(extraction, cues.relative_dates(note), "Relative date '{marker}' cannot be resolved to a calendar date")


def flag_yearless_dates(extraction: EvidencedExtraction, note: str) -> list[str]:
    return _flag_uncovered(extraction, cues.yearless_dates(note), "Date '{marker}' has no year; it cannot be resolved without guessing")


DEFAULT_GUARDRAILS: tuple[Guardrail, ...] = (
    ground_evidence,
    ground_medication_names,
    ground_doses,
    ground_dates,
    drop_negated_symptoms,
    require_status_cue,
    flag_unaddressed_hedges,
    flag_relative_dates,
    flag_yearless_dates,
)


def apply_guardrails(
    extraction: EvidencedExtraction, note: str, guardrails: Iterable[Guardrail] = DEFAULT_GUARDRAILS
) -> tuple[EvidencedExtraction, list[str]]:
    result = extraction.model_copy(deep=True)
    actions = [action for guardrail in guardrails for action in guardrail(result, note)]
    return result, actions
