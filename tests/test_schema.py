import json
from typing import Any

from extractor.schema import EvidencedExtraction, strict_json_schema
from tests.factories import extraction, medication


def _objects(node: Any):
    if isinstance(node, dict):
        if node.get("type") == "object":
            yield node
        for value in node.values():
            yield from _objects(value)
    elif isinstance(node, list):
        for value in node:
            yield from _objects(value)


def test_llm_schema_is_strict_and_self_contained():
    schema = strict_json_schema(EvidencedExtraction)
    assert "$ref" not in json.dumps(schema)
    for node in _objects(schema):
        assert node["additionalProperties"] is False
        assert set(node["required"]) == set(node["properties"])


def test_public_output_has_exactly_the_required_fields():
    public = extraction(medications=[medication("Ramipril", "5mg", "active", "Ramipril 5mg")]).to_public()
    assert set(public.model_dump()) == {"symptoms", "medications", "allergies_or_warnings", "follow_up_actions", "uncertainty_flags"}
    assert public.medications[0].model_dump() == {"name": "Ramipril", "dose": "5mg", "status": "active"}
