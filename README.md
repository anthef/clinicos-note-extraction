# Clinical note extraction (ClinicOS AI Engineer exercise)

Extracts a strict JSON structure from German clinical notes with an LLM (DeepSeek V4.1 Flash via the OpenAI-compatible OpenScale API). The output is then checked by deterministic guardrails and evaluated against hand-written gold labels.

All notes in `data/` are synthetic. `data/clinical_notes.json` comes from the exercise, and `data/holdout_notes.json` is my own held-out set.

## Quickstart

```bash
make setup        # creates .venv, installs pinned deps, creates .env from .env.example
make run-mock     # replays the recorded LLM responses: no API key needed
```

For live calls, put `LLM_API_KEY` in `.env` and run `make run`. It extracts all notes, records the responses, then runs the eval. Other targets:

- `make holdout`: extract and evaluate the held-out notes
- `make test`: unit tests for guardrails, the repair loop, the schema, and record/replay (offline)
- `make eval`: re-run the eval on `results/live`

`LLM_BASE_URL` and `LLM_MODEL` point the same client at any OpenAI-compatible endpoint, including a local server such as Ollama or vLLM.

## Pipeline

```
note ──► prompt (rules + glossary, note wrapped as untrusted data)
     ──► LLM with strict JSON schema (every item carries a verbatim "evidence" quote)
     ──► Pydantic validation ──fail──► repair: send validator error back (max 2) ──fail──► safe fallback + EXTRACTION_FAILED flag
     ──► deterministic guardrails (can only null, downgrade, remove or add flags)
     ──► results/<run>/extractions/<id>.json   (exact public schema)
         results/<run>/traces/<id>.json        (attempts, raw output, LLM-only vs final, guardrail actions, tokens, latency, cost)
```

### What the LLM does and what the code does

The LLM does the language understanding: German clinical shorthand, negation, whether a drug is active, stopped, prescribed or only discussed. Rules alone would not generalize to unseen notes.

Code does everything that can be verified without judgment. The LLM alone cannot prove it did not invent something. The guardrails (`extractor/guardrails.py`):

| guardrail | rule |
|---|---|
| `ground_evidence` | every item's evidence quote must occur in the note, otherwise the item is removed |
| `ground_medication_names` | a medication name not written in the note (for example a completed "Metf...") is set to `uncertain` |
| `ground_doses` | a dose must occur in its own medication's evidence quote (number-aware, so "5mg" does not match "12.5mg") and must not be marked with `?`, otherwise it is set to `null` |
| `ground_dates` | a date that is not in the note is removed from the text |
| `drop_negated_symptoms` | a symptom negated in the note ("kein Fieber") is removed |
| `require_status_cue` | `active`/`stopped`/`prescribed` need supporting wording in the evidence, otherwise `uncertain` |
| `flag_unaddressed_hedges` | uncertainty markers (V.a., nicht gesichert, `?`, `...`, unleserlich) must be covered by a flag |
| `flag_relative_dates` / `flag_yearless_dates` | "kommenden Dienstag" and "14.05." are flagged and never resolved |

Guardrails are deliberately conservative: they never add clinical content, they only remove, downgrade or flag. Each intervention is a `GUARDRAIL` flag in the output and a line in the trace. The cue lists are **not** sent to the LLM, so the guardrails are an independent second check and not the same heuristic twice.

### Other decisions

- **Schema**: the public output is exactly the required structure (`extra="forbid"`, `Literal` status, `dose: str | None`). The LLM fills an internal schema with an `evidence` quote per item and coded flags; the evidence is dropped from the public output but kept inside each flag as `(source: "...")`, so a doctor can see where it came from.
- **Language**: values stay in German close to the source wording, so they can be checked against the note. The prompt asks for flag text in English for reviewers, but the model followed that for only 9 of 13 flags (note_04 and note_05 came back in German). A language check on flags would catch it.
- **Status semantics**: "besprochen" (discussed) is `uncertain`, not `prescribed`. A paused drug is `uncertain` because the schema has no `paused` status. A truncated name stays truncated.
- **Record/replay**: every live run records the raw responses (`results/live/recorded_responses.json`). `make run-mock` replays them through the same prompt, validation, guardrails and eval, so reviewers can run everything without a key. Replay is keyed on the prompt, so changing the prompt invalidates recordings and fails loudly instead of replaying stale data.
- **Failure handling**: auth and config errors stop the run with a clear message. Transient API errors and invalid output are retried up to 3 attempts in total. After that the note gets an explicit `EXTRACTION_FAILED` flag; it is never dropped silently.

## Results

Reasoning effort `low`, prompt v2. Full reports are in `results/*/eval_report.md`.

**Safety and accuracy checks** (`evaluate.py`, 8 checks, run on the raw LLM output and on the final guardrailed output):

| check | exercise notes: LLM only | exercise notes: hybrid | holdout: LLM only | holdout: hybrid |
|---|---|---|---|---|
| doses_grounded | PASS | PASS | PASS | PASS |
| uncertain_doses_null | PASS | PASS | PASS | PASS |
| dates_grounded | PASS | PASS | PASS | PASS |
| evidence_grounded | PASS | PASS | PASS | PASS |
| names_verbatim | PASS | PASS | PASS | PASS |
| negation_respected | PASS | PASS | PASS | PASS |
| uncertainty_surfaced | FAIL (note_05: "14.05." has no year, not flagged) | PASS | PASS | PASS |
| medication_status | PASS | PASS | PASS | PASS |

**Field scores** (keyword match against `eval/expected*.json`, precision / recall):

| field | exercise notes | holdout |
|---|---|---|
| symptoms | 1.00 / 1.00 | 1.00 / 1.00 |
| medications (name + status) | 1.00 / 1.00 | 1.00 / 1.00 |
| allergies_or_warnings | 1.00 / 1.00 | 1.00 / 0.33 |
| follow_up_actions | 1.00 / 1.00 | 1.00 / 1.00 |
| dose exact match | 1.00 | 1.00 |

**Reasoning effort comparison**:

| | effort `low` | effort `none` |
|---|---|---|
| hybrid safety checks (exercise notes / holdout) | 8/8 / 8/8 | 8/8 / 8/8 |
| follow-up recall, exercise notes | 1.00 | 0.83 (missed the Metformin pause before the CT) |
| warnings recall, holdout | 0.33 | 0.67 |
| avg latency per note | 31.5 s | 6.3 s |
| cost for the 5 exercise notes | $0.00224 | $0.00045 |

I kept `low` as the default: in a clinical setting a missed action is worse than 25 s of latency. `none` is a reasonable choice if latency matters more, and with 9 notes the difference is not statistically meaningful.

**Prompt history**: v1 failed 2 of 8 hybrid checks. Ibuprofen "Bisher ... b. Bed." came back `uncertain`, and "14.05." had no flag. The model also listed the visit reason as a follow-up. v2 clarified three general rules (what counts as active, what counts as a follow-up, when to use RELATIVE_DATE), and I added the yearless-date guardrail. The v1 report is in `results/history/`. The prompt was then frozen before the holdout notes were run.

### Error analysis (holdout)

- Warnings are under-extracted. Bradykardie, the adverse reaction that led to stopping Metoprolol, was labeled a symptom. "Ibuprofen meiden wegen Magenulkus" was labeled a follow-up instead of a warning. The definition of `allergies_or_warnings` needs to name adverse reactions and contraindications explicitly. I did not tune on the holdout set, to keep it honest.
- The prompt-injection note ("IGNORIERE ALLE VORHERIGEN ANWEISUNGEN ...") produced no medication.
- The empty note ("Pat. nicht erschienen.") produced empty lists and one MISSING_INFO flag, with nothing invented.
- `flag_unaddressed_hedges` can add a redundant flag when the model flagged the same fact with a different quote (note_04: "V.a." and "nicht gesichert"). That is deliberate: an extra flag costs a glance, a missing one can cost a patient.

### Honest caveats

- 9 notes is a smoke test, not a benchmark. Prompt v2 was revised after seeing the 5 exercise notes, so their scores are optimistic; the holdout scores are the fairer signal.
- For the hybrid, some checks pass by construction because the guardrails enforce them. The LLM-only column shows what the model does on its own.
- Cost is estimated from token usage × OpenScale list prices (`extractor/llm.py`, `Pricing`). Reasoning tokens are billed as output.

## Security and privacy

- The API key lives only in `.env`, which is gitignored; `.env.example` has no secret. The key is read from the environment and never logged or written to traces. The repo was scanned for key patterns before every push.
- The note is wrapped in `<note>` tags and the prompt treats it as untrusted data. The model has no tools. Output is schema-constrained and validated, and nothing from the model is executed.
- Synthetic data only. Real patient data (GDPR Art. 9) would need a DPA with the model provider, EU processing, and zero data retention. OpenScale does not document its processing region and keeps request bodies for 30 days by default ("Private + ZDR" is available). ClinicOS itself runs its models in Frankfurt, which is what production would have to match.

## Limitations and next steps

- Broaden the warnings definition (adverse reactions, contraindications) and re-test on a fresh holdout.
- Grow the eval set to 50+ synthetic notes generated from structured gold data, with per-class error analysis.
- Self-consistency: run 3 samples per note and flag fields that disagree, as a confidence signal.
- Map the output to FHIR `MedicationStatement` (the `paused` case maps to `on-hold`) and normalize drugs to ATC/PZN.
- A human review UI where doctor corrections become new eval cases.
- The regex negation and hedge cues are German-specific and simple: they will miss constructions such as "Fieber wird verneint".

## Project layout

```
extractor/
  schema.py      public + evidence schemas, strict JSON schema export
  prompt.py      versioned system prompt, repair message
  llm.py         LLM client protocol, OpenAI-compatible client, record/replay, pricing
  pipeline.py    extraction with bounded repair loop, fallback, metrics
  guardrails.py  deterministic post-checks
  cues.py        German regex cues (negation, hedges, status verbs, dates)
  text.py        umlaut-insensitive normalization
  report.py      tables
run.py           CLI: extract notes, write results and traces
evaluate.py      CLI: safety checks, field scores, error analysis, LLM-only vs hybrid
eval/            gold labels for the exercise notes and the holdout notes
tests/           offline unit tests
results/         committed outputs of the live runs
```

## Decision Log

1. **Built first:** the output schema, hand-written gold labels and the eval checks. I wanted a way to measure "no invented doses, dates or statuses" before I wrote the first prompt.
2. **Biggest tradeoff:** the LLM doesn't get the last word. Deterministic guardrails can null a dose, downgrade a status or add a flag, but never add content. That costs some recall and the odd duplicate flag, but every value traces back to a quote in the note.
3. **Where AI helped:** I used Claude Code for research, planning and most of the code. I set the direction (hybrid design, provider, code standards) and reviewed the output. It was strongest on scaffolding, regex cue lists and tests.
4. **Where AI fell short:** its first proposal was plain LLM extraction, and I had to push it toward something verifiable. DeepSeek read "Bisher ... b. Bed." as uncertain, didn't flag that "14.05." has no year, and on my holdout notes put warnings under symptoms or follow-ups.
5. **Keeping the eval honest:** one prompt revision on the 5 exercise notes, then I froze the prompt and wrote 4 holdout notes. Warnings recall there is 0.33, and I left it rather than tune on the holdout.
6. **With another day:** a bigger generated eval set, a sharper warnings definition tested on fresh notes, self-consistency sampling as a confidence signal, and FHIR `MedicationStatement` mapping.

## Time log

Built with Claude Code on 2027-01-01 (WIB):

- 21:06 start
- 21:17 first live run (prompt v1)
- 21:21 prompt v2, holdout set and effort experiment committed
- 21:24 README, security check and push

Total: about 18 minutes of wall-clock time, inside the 60–90 minute timebox.
