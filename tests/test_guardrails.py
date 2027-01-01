from extractor.guardrails import apply_guardrails
from extractor.schema import Finding, Flag, FlagCode
from tests.factories import extraction, medication

NOTE = "Pat. klagt ueber Reizhusten, kein Fieber. Ramipril 5mg eingenommen. 'Metf... 1000?' Termin am kommenden Dienstag."


def guarded(**fields: object):
    return apply_guardrails(extraction(**fields), NOTE)


def test_invented_dose_is_nulled():
    result, actions = guarded(medications=[medication("Ramipril", "10mg", "active", "Ramipril 5mg eingenommen")])
    assert result.medications[0].dose is None
    assert actions


def test_questioned_dose_is_nulled():
    result, _ = guarded(medications=[medication("Metf...", "1000", "uncertain", "Metf... 1000?")])
    assert result.medications[0].dose is None


def test_ungrounded_item_is_removed():
    result, _ = guarded(symptoms=[Finding(text="Kopfschmerzen", evidence="starke Kopfschmerzen")])
    assert result.symptoms == []


def test_negated_symptom_is_removed():
    result, _ = guarded(symptoms=[Finding(text="Fieber", evidence="kein Fieber")])
    assert result.symptoms == []


def test_status_without_supporting_wording_becomes_uncertain():
    result, _ = guarded(medications=[medication("Ramipril", "5mg", "stopped", "Ramipril 5mg eingenommen")])
    assert result.medications[0].status == "uncertain"


def test_completed_medication_name_becomes_uncertain():
    result, _ = guarded(medications=[medication("Metformin", None, "uncertain", "Metf... 1000?")])
    assert any("Metformin" in flag.text for flag in result.uncertainty_flags)


def test_invented_date_is_removed():
    result, _ = guarded(follow_up_actions=[Finding(text="Termin am 14.05.2027", evidence="Termin am kommenden Dienstag")])
    assert "14.05.2027" not in result.follow_up_actions[0].text


def test_unflagged_uncertainty_markers_are_flagged():
    result, _ = guarded()
    flagged = " ".join(flag.evidence for flag in result.uncertainty_flags)
    assert "Metf..." in flagged
    assert "1000?" in flagged
    assert "kommenden Dienstag" in flagged


def test_grounded_extraction_is_left_untouched():
    original = extraction(
        symptoms=[Finding(text="Reizhusten", evidence="Reizhusten")],
        medications=[medication("Ramipril", "5mg", "active", "Ramipril 5mg eingenommen")],
        uncertainty_flags=[
            Flag(code=FlagCode.AMBIGUOUS, text="Illegible medication and dose", evidence="'Metf... 1000?'"),
            Flag(code=FlagCode.RELATIVE_DATE, text="Appointment date is relative", evidence="kommenden Dienstag"),
        ],
    )
    result, actions = apply_guardrails(original, NOTE)
    assert actions == []
    assert result == original


def test_input_is_not_mutated():
    original = extraction(medications=[medication("Ramipril", "10mg", "active", "Ramipril 5mg eingenommen")])
    apply_guardrails(original, NOTE)
    assert original.medications[0].dose == "10mg"


def test_date_without_year_is_flagged():
    result, _ = apply_guardrails(extraction(), "Pause vor KM-CT am 14.05. bitte pruefen.")
    assert any(flag.evidence == "14.05." for flag in result.uncertainty_flags)


def test_dose_that_is_only_a_substring_of_another_dose_is_nulled():
    note = "Umstellung auf Ramipril 5mg + HCT 12.5mg besprochen."
    wrong = medication("HCT", "2.5mg", "uncertain", "HCT 12.5mg besprochen")
    result, _ = apply_guardrails(extraction(medications=[wrong]), note)
    assert result.medications[0].dose is None


def test_dose_borrowed_from_another_medication_is_nulled():
    note = "Ramipril 5mg eingenommen, HCT 12.5mg besprochen."
    borrowed = medication("Ramipril", "12.5mg", "active", "Ramipril 5mg eingenommen")
    result, _ = apply_guardrails(extraction(medications=[borrowed]), note)
    assert result.medications[0].dose is None
