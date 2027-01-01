from extractor.schema import EvidencedExtraction, EvidencedMedication


def extraction(**fields: object) -> EvidencedExtraction:
    empty = {"symptoms": [], "medications": [], "allergies_or_warnings": [], "follow_up_actions": [], "uncertainty_flags": []}
    return EvidencedExtraction.model_validate({**empty, **fields})


def medication(name: str, dose: str | None, status: str, evidence: str) -> EvidencedMedication:
    return EvidencedMedication(name=name, dose=dose, status=status, evidence=evidence)
