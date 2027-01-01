import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

from extractor.config import Settings
from extractor.llm import LLMClient, LLMConfigError, OpenAICompatibleClient, RecordingClient, ReplayClient
from extractor.pipeline import Extractor, NoteResult
from extractor.report import run_summary
from extractor.schema import EvidencedExtraction, load_notes, strict_json_schema

LIVE = Path("results/live")
REPLAY = Path("results/replay")
RECORDINGS = "recorded_responses.json"


def build_client(settings: Settings, replay: bool) -> LLMClient:
    if replay:
        return ReplayClient(LIVE / RECORDINGS)
    return RecordingClient(
        OpenAICompatibleClient(
            api_key=settings.api_key,
            base_url=settings.base_url,
            model=settings.model,
            reasoning_effort=settings.reasoning_effort,
            schema=strict_json_schema(EvidencedExtraction),
        )
    )


def write_results(directory: Path, results: list[NoteResult]) -> None:
    for name in ("extractions", "traces"):
        (directory / name).mkdir(parents=True, exist_ok=True)
    for result in results:
        (directory / "extractions" / f"{result.note_id}.json").write_text(
            result.final.to_public().model_dump_json(indent=2), encoding="utf-8"
        )
        (directory / "traces" / f"{result.note_id}.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract structured data from clinical notes.")
    parser.add_argument("--replay", action="store_true", help="replay recorded LLM responses instead of calling the API")
    parser.add_argument("--notes", type=Path, default=Path("data/clinical_notes.json"))
    parser.add_argument("--output", type=Path, help="output directory (default: results/live, or results/replay)")
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()

    load_dotenv()
    settings = Settings.from_env()
    output = args.output or (REPLAY if args.replay else LIVE)
    try:
        client = build_client(settings, args.replay)
        extractor = Extractor(client, settings.pricing, settings.max_repairs)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            results = list(pool.map(extractor.extract, load_notes(args.notes)))
    except LLMConfigError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    write_results(output, results)
    if isinstance(client, RecordingClient):
        client.save(output / RECORDINGS)
    table = run_summary(results)
    (output / "summary.md").write_text(f"# Run summary ({client.model})\n\n{table}\n", encoding="utf-8")
    print(f"{table}\n\nresults written to {output}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
