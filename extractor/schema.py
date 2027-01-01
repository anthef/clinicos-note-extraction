from enum import StrEnum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, TypeAdapter

Status = Literal["active", "stopped", "prescribed", "uncertain"]


class FlagCode(StrEnum):
    MISSING_INFO = "MISSING_INFO"
    AMBIGUOUS = "AMBIGUOUS"
    UNCONFIRMED = "UNCONFIRMED"
    RELATIVE_DATE = "RELATIVE_DATE"
    GUARDRAIL = "GUARDRAIL"
    EXTRACTION_FAILED = "EXTRACTION_FAILED"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Note(Strict):
    id: str
    language: str
    text: str


class Medication(Strict):
    name: str
    dose: str | None
    status: Status


class Extraction(Strict):
    symptoms: list[str]
    medications: list[Medication]
    allergies_or_warnings: list[str]
    follow_up_actions: list[str]
    uncertainty_flags: list[str]


class Finding(Strict):
    text: str
    evidence: str

    @property
    def label(self) -> str:
        return self.text


class EvidencedMedication(Medication):
    evidence: str

    @property
    def label(self) -> str:
        return self.name


class Flag(Strict):
    code: FlagCode
    text: str
    evidence: str

    def render(self) -> str:
        source = f' (source: "{self.evidence}")' if self.evidence else ""
        return f"{self.code}: {self.text}{source}"


class EvidencedExtraction(Strict):
    symptoms: list[Finding]
    medications: list[EvidencedMedication]
    allergies_or_warnings: list[Finding]
    follow_up_actions: list[Finding]
    uncertainty_flags: list[Flag]

    @classmethod
    def failed(cls, reason: str) -> "EvidencedExtraction":
        return cls(
            symptoms=[],
            medications=[],
            allergies_or_warnings=[],
            follow_up_actions=[],
            uncertainty_flags=[Flag(code=FlagCode.EXTRACTION_FAILED, text=reason, evidence="")],
        )

    def to_public(self) -> Extraction:
        return Extraction(
            symptoms=[item.text for item in self.symptoms],
            medications=[Medication(**item.model_dump(exclude={"evidence"})) for item in self.medications],
            allergies_or_warnings=[item.text for item in self.allergies_or_warnings],
            follow_up_actions=[item.text for item in self.follow_up_actions],
            uncertainty_flags=[flag.render() for flag in self.uncertainty_flags],
        )


def strict_json_schema(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    definitions = schema.pop("$defs", {})

    def inline(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return inline(definitions[node["$ref"].rsplit("/", 1)[-1]])
            return {key: inline(value) for key, value in node.items()}
        if isinstance(node, list):
            return [inline(item) for item in node]
        return node

    return inline(schema)


def load_notes(path: Path) -> list[Note]:
    return TypeAdapter(list[Note]).validate_json(path.read_text(encoding="utf-8"))
