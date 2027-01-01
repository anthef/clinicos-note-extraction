from collections.abc import Iterable
from time import perf_counter

from pydantic import BaseModel

from extractor.guardrails import DEFAULT_GUARDRAILS, Guardrail, apply_guardrails
from extractor.llm import Completion, LLMClient, LLMError, Message, Pricing, Usage
from extractor.prompt import PROMPT_VERSION, build_messages, repair_messages
from extractor.schema import EvidencedExtraction, Note


class Attempt(BaseModel):
    completion: Completion | None
    error: str | None


class NoteResult(BaseModel):
    note_id: str
    model: str
    prompt_version: str
    attempts: list[Attempt]
    llm_output: EvidencedExtraction | None
    final: EvidencedExtraction
    guardrail_actions: list[str]
    latency_s: float
    usage: Usage
    cost_usd: float


class Extractor:
    def __init__(
        self,
        client: LLMClient,
        pricing: Pricing,
        max_repairs: int = 2,
        guardrails: Iterable[Guardrail] = DEFAULT_GUARDRAILS,
    ) -> None:
        self._client = client
        self._pricing = pricing
        self._max_attempts = max_repairs + 1
        self._guardrails = tuple(guardrails)

    def extract(self, note: Note) -> NoteResult:
        started = perf_counter()
        attempts, llm_output = self._extract_with_repair(build_messages(note.text))
        if llm_output is None:
            final = EvidencedExtraction.failed(f"No valid output after {len(attempts)} attempts; manual review required")
            actions: list[str] = []
        else:
            final, actions = apply_guardrails(llm_output, note.text, self._guardrails)
        usage = sum((attempt.completion.usage for attempt in attempts if attempt.completion), Usage())
        return NoteResult(
            note_id=note.id,
            model=self._client.model,
            prompt_version=PROMPT_VERSION,
            attempts=attempts,
            llm_output=llm_output,
            final=final,
            guardrail_actions=actions,
            latency_s=round(perf_counter() - started, 2),
            usage=usage,
            cost_usd=self._pricing.cost(usage),
        )

    def _extract_with_repair(self, messages: list[Message]) -> tuple[list[Attempt], EvidencedExtraction | None]:
        attempts = []
        for _ in range(self._max_attempts):
            try:
                completion = self._client.complete(messages)
            except LLMError as error:
                attempts.append(Attempt(completion=None, error=str(error)))
                continue
            try:
                parsed = _parse(completion)
            except ValueError as error:
                attempts.append(Attempt(completion=completion, error=str(error)))
                messages = repair_messages(messages, completion.content, str(error))
                continue
            attempts.append(Attempt(completion=completion, error=None))
            return attempts, parsed
        return attempts, None


def _parse(completion: Completion) -> EvidencedExtraction:
    if completion.finish_reason == "length":
        raise ValueError("Output was cut off at the token limit. Return a shorter JSON object.")
    return EvidencedExtraction.model_validate_json(completion.content)
