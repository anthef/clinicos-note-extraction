import os
from dataclasses import dataclass, field

from extractor.llm import Pricing


@dataclass(frozen=True)
class Settings:
    api_key: str
    base_url: str
    model: str
    reasoning_effort: str
    max_repairs: int
    pricing: Pricing = field(default_factory=Pricing)

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            api_key=os.getenv("LLM_API_KEY", ""),
            base_url=os.getenv("LLM_BASE_URL", "https://api.openscale.so/v1"),
            model=os.getenv("LLM_MODEL", "deepseek/deepseek-v4.1-flash"),
            reasoning_effort=os.getenv("LLM_REASONING_EFFORT", "low"),
            max_repairs=int(os.getenv("MAX_REPAIRS", "2")),
        )
