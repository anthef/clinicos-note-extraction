from pathlib import Path

import pytest

from extractor.llm import Completion, LLMError, Pricing, RecordingClient, ReplayClient, Usage
from extractor.pipeline import Extractor
from extractor.schema import FlagCode, Note
from tests.factories import extraction

NOTE = Note(id="n1", language="de", text="Pat. ohne Beschwerden.")
VALID = extraction().model_dump_json()


class ScriptedClient:
    model = "scripted"

    def __init__(self, *outputs: str | Exception) -> None:
        self._outputs = list(outputs)
        self.calls: list[list[dict[str, str]]] = []

    def complete(self, messages: list[dict[str, str]]) -> Completion:
        self.calls.append(messages)
        output = self._outputs.pop(0)
        if isinstance(output, Exception):
            raise output
        return Completion(content=output, finish_reason="stop", usage=Usage(input_tokens=100, output_tokens=50))


def test_invalid_output_is_repaired_with_validator_feedback():
    client = ScriptedClient('{"symptoms": [', VALID)
    result = Extractor(client, Pricing()).extract(NOTE)
    assert len(result.attempts) == 2
    assert result.llm_output is not None
    assert "rejected" in client.calls[1][-1]["content"]


def test_falls_back_safely_when_attempts_run_out():
    client = ScriptedClient("", "not json", "{}")
    result = Extractor(client, Pricing(), max_repairs=2).extract(NOTE)
    assert result.llm_output is None
    assert result.final.uncertainty_flags[0].code == FlagCode.EXTRACTION_FAILED
    assert len(result.attempts) == 3


def test_transient_llm_error_is_retried():
    result = Extractor(ScriptedClient(LLMError("timeout"), VALID), Pricing()).extract(NOTE)
    assert len(result.attempts) == 2
    assert result.llm_output is not None


def test_cost_is_computed_from_token_usage():
    result = Extractor(ScriptedClient(VALID), Pricing()).extract(NOTE)
    assert result.cost_usd == pytest.approx((100 * 0.06 + 50 * 0.24) / 1_000_000)


def test_recorded_responses_replay_identically(tmp_path: Path):
    recorder = RecordingClient(ScriptedClient(VALID))
    live = Extractor(recorder, Pricing()).extract(NOTE)
    recorder.save(tmp_path / "recordings.json")
    replayed = Extractor(ReplayClient(tmp_path / "recordings.json"), Pricing()).extract(NOTE)
    assert replayed.final == live.final
