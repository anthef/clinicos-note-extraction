import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import openai
from pydantic import BaseModel

Message = dict[str, str]


class Usage(BaseModel):
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    reasoning_tokens: int = 0

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(**{name: getattr(self, name) + getattr(other, name) for name in Usage.model_fields})


class Completion(BaseModel):
    content: str
    finish_reason: str
    usage: Usage


@dataclass(frozen=True)
class Pricing:
    input_per_m: float = 0.06
    cached_per_m: float = 0.003
    output_per_m: float = 0.24

    def cost(self, usage: Usage) -> float:
        uncached = usage.input_tokens - usage.cached_tokens
        total = uncached * self.input_per_m + usage.cached_tokens * self.cached_per_m + usage.output_tokens * self.output_per_m
        return total / 1_000_000


class LLMError(Exception):
    pass


class LLMConfigError(Exception):
    pass


class LLMClient(Protocol):
    model: str

    def complete(self, messages: list[Message]) -> Completion: ...


def request_key(messages: list[Message]) -> str:
    return hashlib.sha256(json.dumps(messages[:2], sort_keys=True).encode()).hexdigest()[:16]


_FATAL = (openai.AuthenticationError, openai.PermissionDeniedError, openai.NotFoundError, openai.BadRequestError)


class OpenAICompatibleClient:
    def __init__(self, api_key: str, base_url: str, model: str, reasoning_effort: str, schema: dict[str, Any]) -> None:
        if not api_key:
            raise LLMConfigError("LLM_API_KEY is not set. Add it to .env, or run `make run-mock` to replay recorded responses.")
        self.model = model
        self._client = openai.OpenAI(api_key=api_key, base_url=base_url, timeout=90, max_retries=2)
        self._options = {
            "model": model,
            "reasoning_effort": reasoning_effort,
            "max_tokens": 8192,
            "response_format": {"type": "json_schema", "json_schema": {"name": "extraction", "strict": True, "schema": schema}},
        }

    def complete(self, messages: list[Message]) -> Completion:
        try:
            response = self._client.chat.completions.create(messages=messages, **self._options)
        except _FATAL as error:
            raise LLMConfigError(f"{type(error).__name__}: {error}") from error
        except openai.APIError as error:
            raise LLMError(f"{type(error).__name__}: {error}") from error
        choice = response.choices[0]
        return Completion(
            content=choice.message.content or "",
            finish_reason=choice.finish_reason or "",
            usage=_usage(response.usage),
        )


def _usage(raw: Any) -> Usage:
    if raw is None:
        return Usage()
    return Usage(
        input_tokens=raw.prompt_tokens or 0,
        cached_tokens=getattr(raw.prompt_tokens_details, "cached_tokens", None) or 0,
        output_tokens=raw.completion_tokens or 0,
        reasoning_tokens=getattr(raw.completion_tokens_details, "reasoning_tokens", None) or 0,
    )


class RecordingClient:
    def __init__(self, inner: LLMClient) -> None:
        self.model = inner.model
        self._inner = inner
        self._recordings: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def complete(self, messages: list[Message]) -> Completion:
        completion = self._inner.complete(messages)
        self._recordings[request_key(messages)].append(completion.model_dump())
        return completion

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self._recordings, indent=2, ensure_ascii=False), encoding="utf-8")


class ReplayClient:
    def __init__(self, path: Path) -> None:
        if not path.exists():
            raise LLMConfigError(f"No recordings at {path}. Run `make run` once with LLM_API_KEY set.")
        self.model = "replay"
        self._recordings = json.loads(path.read_text(encoding="utf-8"))
        self._calls: dict[str, int] = defaultdict(int)

    def complete(self, messages: list[Message]) -> Completion:
        key = request_key(messages)
        recorded = self._recordings.get(key)
        if not recorded:
            raise LLMConfigError("No recorded response for this note and prompt version. Run `make run` with LLM_API_KEY set.")
        index = min(self._calls[key], len(recorded) - 1)
        self._calls[key] += 1
        return Completion.model_validate(recorded[index])
