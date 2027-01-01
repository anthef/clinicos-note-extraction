import argparse
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from extractor import cues
from extractor.guardrails import FINDING_FIELDS
from extractor.pipeline import NoteResult
from extractor.report import markdown_table, run_summary
from extractor.schema import EvidencedExtraction, EvidencedMedication, Extraction, FlagCode, Note, Status, load_notes
from extractor.text import compact, contains, words

NOTES = Path("data/clinical_notes.json")
GOLD = Path("eval/expected.json")


class GoldMedication(BaseModel):
    name: str
    dose: str | None
    status: Status


class GoldNote(BaseModel):
    symptoms: list[str]
    medications: list[GoldMedication]
    allergies_or_warnings: list[str]
    follow_up_actions: list[str]
    required_flags: list[str]
    optional: dict[str, list[str]]


@dataclass(frozen=True)
class Case:
    note: Note
    gold: GoldNote
    extraction: EvidencedExtraction


Check = Callable[[Sequence[Case]], list[str]]


def _named(medications: Sequence[EvidencedMedication], name: str) -> list[EvidencedMedication]:
    return [medication for medication in medications if contains(medication.name, name)]


def _texts(extraction: EvidencedExtraction) -> list[str]:
    return [item.text for field in FINDING_FIELDS for item in getattr(extraction, field)] + [
        flag.text for flag in extraction.uncertainty_flags
    ]


def doses_grounded(cases: Sequence[Case]) -> list[str]:
    return [
        f"{case.note.id}: dose '{medication.dose}' for {medication.name} is not grounded in its evidence"
        for case in cases
        for medication in case.extraction.medications
        if medication.dose and not (contains(case.note.text, medication.evidence) and cues.mentions(medication.evidence, medication.dose))
    ]


def uncertain_doses_null(cases: Sequence[Case]) -> list[str]:
    return [
        f"{case.note.id}: {medication.name} should have dose null, got '{medication.dose}'"
        for case in cases
        for gold in case.gold.medications
        if gold.dose is None
        for medication in _named(case.extraction.medications, gold.name)
        if medication.dose is not None
    ]


def dates_grounded(cases: Sequence[Case]) -> list[str]:
    return [
        f"{case.note.id}: date '{date}' is not in the note"
        for case in cases
        for text in _texts(case.extraction)
        for date in cues.dates(text)
        if not cues.mentions(case.note.text, date)
    ]


def evidence_grounded(cases: Sequence[Case]) -> list[str]:
    return [
        f"{case.note.id}: evidence for '{item.label}' is not in the note"
        for case in cases
        for field in (*FINDING_FIELDS, "medications")
        for item in getattr(case.extraction, field)
        if not contains(case.note.text, item.evidence)
    ]


def names_verbatim(cases: Sequence[Case]) -> list[str]:
    return [
        f"{case.note.id}: medication name '{medication.name}' is not written in the note"
        for case in cases
        for medication in case.extraction.medications
        if not contains(case.note.text, medication.name)
    ]


def negation_respected(cases: Sequence[Case]) -> list[str]:
    return [
        f"{case.note.id}: symptom '{symptom.text}' is negated in the note"
        for case in cases
        for symptom in case.extraction.symptoms
        if words(symptom.text) & cues.negated_terms(case.note.text)
    ]


def uncertainty_surfaced(cases: Sequence[Case]) -> list[str]:
    return [
        f"{case.note.id}: no flag mentions '{keyword}'"
        for case in cases
        for keyword in case.gold.required_flags
        if not any(contains(f"{flag.text} {flag.evidence}", keyword) for flag in case.extraction.uncertainty_flags)
    ]


def medication_status(cases: Sequence[Case]) -> list[str]:
    failures = []
    for case in cases:
        for gold in case.gold.medications:
            found = [medication.status for medication in _named(case.extraction.medications, gold.name)]
            if gold.status not in found:
                failures.append(f"{case.note.id}: {gold.name} expected '{gold.status}', got {found or 'nothing'}")
    return failures


CHECKS: dict[str, Check] = {
    "doses_grounded": doses_grounded,
    "uncertain_doses_null": uncertain_doses_null,
    "dates_grounded": dates_grounded,
    "evidence_grounded": evidence_grounded,
    "names_verbatim": names_verbatim,
    "negation_respected": negation_respected,
    "uncertainty_surfaced": uncertainty_surfaced,
    "medication_status": medication_status,
}


def _ratio(numerator: int, denominator: int) -> str:
    return f"{numerator / denominator:.2f}" if denominator else "1.00"


def _compare(
    predicted: Sequence[Any], gold: Sequence[Any], optional: Sequence[str], match: Callable, match_optional: Callable
) -> tuple[int, list[Any], list[Any]]:
    relevant = [item for item in predicted if any(match(item, g) for g in gold) or not any(match_optional(item, o) for o in optional)]
    unexpected = [item for item in relevant if not any(match(item, g) for g in gold)]
    missed = [g for g in gold if not any(match(item, g) for item in predicted)]
    return len(relevant), unexpected, missed


def _describe(gold: Any) -> str:
    return f"{gold.name} ({gold.status})" if isinstance(gold, GoldMedication) else gold


def _finding_match(item: Any, keyword: str) -> bool:
    return contains(f"{item.text} {item.evidence}", keyword)


def _medication_match(item: EvidencedMedication, gold: GoldMedication) -> bool:
    return contains(item.name, gold.name) and item.status == gold.status


def _name_match(item: EvidencedMedication, name: str) -> bool:
    return contains(item.name, name)


def field_scores(cases: Sequence[Case]) -> tuple[dict[str, tuple[str, str]], list[str]]:
    scores, misses = {}, []
    for field in (*FINDING_FIELDS, "medications"):
        matchers = (_medication_match, _name_match) if field == "medications" else (_finding_match, _finding_match)
        relevant_total = unexpected_total = gold_total = missed_total = 0
        for case in cases:
            gold = getattr(case.gold, field)
            relevant, unexpected, missed = _compare(getattr(case.extraction, field), gold, case.gold.optional.get(field, []), *matchers)
            relevant_total, unexpected_total = relevant_total + relevant, unexpected_total + len(unexpected)
            gold_total, missed_total = gold_total + len(gold), missed_total + len(missed)
            misses += [f"{case.note.id} {field}: missed '{_describe(item)}'" for item in missed]
            misses += [f"{case.note.id} {field}: unexpected '{item.label}'" for item in unexpected]
        scores[field] = (
            _ratio(relevant_total - unexpected_total, relevant_total),
            _ratio(gold_total - missed_total, gold_total),
        )
    doses = [
        any(compact(m.dose or "") == compact(gold.dose or "") for m in _named(case.extraction.medications, gold.name))
        for case in cases
        for gold in case.gold.medications
    ]
    scores["dose_exact_match"] = (_ratio(sum(doses), len(doses)), "")
    return scores, misses


def integrity(directory: Path, notes: Sequence[Note], results: Sequence[NoteResult]) -> list[str]:
    failures = []
    for note in notes:
        path = directory / "extractions" / f"{note.id}.json"
        try:
            Extraction.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValidationError) as error:
            failures.append(f"{note.id}: invalid or missing output ({type(error).__name__})")
    failures += [
        f"{result.note_id}: extraction failed after {len(result.attempts)} attempts"
        for result in results
        if any(flag.code == FlagCode.EXTRACTION_FAILED for flag in result.final.uncertainty_flags)
    ]
    return failures


VARIANTS: dict[str, Callable[[NoteResult], EvidencedExtraction]] = {
    "llm_only": lambda result: result.llm_output or EvidencedExtraction.failed("no valid LLM output"),
    "hybrid": lambda result: result.final,
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate extraction results against gold labels.")
    parser.add_argument("results", type=Path, nargs="?", default=Path("results/live"))
    parser.add_argument("--notes", type=Path, default=NOTES)
    parser.add_argument("--gold", type=Path, default=GOLD)
    args = parser.parse_args()

    notes = load_notes(args.notes)
    gold = {key: GoldNote.model_validate(value) for key, value in json.loads(args.gold.read_text(encoding="utf-8")).items()}
    results = [NoteResult.model_validate_json((args.results / "traces" / f"{note.id}.json").read_text(encoding="utf-8")) for note in notes]
    cases = {
        variant: [Case(note, gold[note.id], select(result)) for note, result in zip(notes, results, strict=True)]
        for variant, select in VARIANTS.items()
    }
    outcomes = {variant: {name: check(variant_cases) for name, check in CHECKS.items()} for variant, variant_cases in cases.items()}
    scored = {variant: field_scores(variant_cases) for variant, variant_cases in cases.items()}
    scores = {variant: result[0] for variant, result in scored.items()}
    misses = [f"- [{variant}] {miss}" for variant, result in scored.items() for miss in result[1]]
    integrity_failures = integrity(args.results, notes, results)

    def verdict(failures: list[str]) -> str:
        return "PASS" if not failures else f"FAIL ({len(failures)})"

    check_table = markdown_table(
        ("check", *VARIANTS), [(name, *(verdict(outcomes[variant][name]) for variant in VARIANTS)) for name in CHECKS]
    )
    score_table = markdown_table(
        ("field", *(f"{variant} {metric}" for variant in VARIANTS for metric in ("precision", "recall"))),
        [(field, *(value for variant in VARIANTS for value in scores[variant][field])) for field in scores["hybrid"]],
    )
    details = [f"- [{variant}] {name}: {failure}" for variant in VARIANTS for name in CHECKS for failure in outcomes[variant][name]]
    repairs = sum(len(result.attempts) - 1 for result in results)
    report = "\n\n".join(
        [
            "# Evaluation report",
            f"Pipeline integrity (every note has a schema-valid output, no failed extraction): {verdict(integrity_failures)}",
            *(f"- {failure}" for failure in integrity_failures),
            f"Repair attempts used: {repairs}",
            "## Safety and accuracy checks",
            check_table,
            "## Failures",
            "\n".join(details) or "none",
            f"## Field scores (keyword match against {args.gold})",
            score_table,
            "## Field misses (error analysis)",
            "\n".join(misses) or "none",
            "## Latency and estimated cost per note",
            run_summary(results),
        ]
    )
    (args.results / "eval_report.md").write_text(report + "\n", encoding="utf-8")
    print(report)
    hybrid_failed = any(outcomes["hybrid"].values()) or integrity_failures
    return 1 if hybrid_failed else 0


if __name__ == "__main__":
    sys.exit(main())
