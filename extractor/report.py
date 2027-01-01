from collections.abc import Iterable, Sequence

from extractor.pipeline import NoteResult


def markdown_table(headers: Sequence[object], rows: Iterable[Sequence[object]]) -> str:
    cells = [[str(value) for value in headers], *([str(value) for value in row] for row in rows)]
    widths = [max(len(row[index]) for row in cells) for index in range(len(headers))]

    def line(row: list[str]) -> str:
        return "| " + " | ".join(value.ljust(width) for value, width in zip(row, widths, strict=True)) + " |"

    separator = "|" + "|".join("-" * (width + 2) for width in widths) + "|"
    return "\n".join([line(cells[0]), separator, *(line(row) for row in cells[1:])])


def run_summary(results: Sequence[NoteResult]) -> str:
    headers = ("note", "attempts", "latency_s", "input_tok", "output_tok", "reasoning_tok", "est_cost_usd", "guardrail_actions", "flags")
    rows: list[Sequence[object]] = [
        (
            result.note_id,
            len(result.attempts),
            f"{result.latency_s:.2f}",
            result.usage.input_tokens,
            result.usage.output_tokens,
            result.usage.reasoning_tokens,
            f"{result.cost_usd:.6f}",
            len(result.guardrail_actions),
            len(result.final.uncertainty_flags),
        )
        for result in results
    ]
    rows.append(
        (
            "total",
            sum(len(result.attempts) for result in results),
            f"{sum(result.latency_s for result in results):.2f}",
            sum(result.usage.input_tokens for result in results),
            sum(result.usage.output_tokens for result in results),
            sum(result.usage.reasoning_tokens for result in results),
            f"{sum(result.cost_usd for result in results):.6f}",
            sum(len(result.guardrail_actions) for result in results),
            sum(len(result.final.uncertainty_flags) for result in results),
        )
    )
    return markdown_table(headers, rows)
