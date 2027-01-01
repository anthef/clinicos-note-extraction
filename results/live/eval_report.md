# Evaluation report

Pipeline integrity (every note has a schema-valid output, no failed extraction): PASS

Repair attempts used: 0

## Safety and accuracy checks

| check                | llm_only | hybrid |
|----------------------|----------|--------|
| doses_grounded       | PASS     | PASS   |
| uncertain_doses_null | PASS     | PASS   |
| dates_grounded       | PASS     | PASS   |
| evidence_grounded    | PASS     | PASS   |
| names_verbatim       | PASS     | PASS   |
| negation_respected   | PASS     | PASS   |
| uncertainty_surfaced | FAIL (1) | PASS   |
| medication_status    | PASS     | PASS   |

## Failures

- [llm_only] uncertainty_surfaced: note_05: no flag mentions '14.05'

## Field scores (keyword match against eval/expected.json)

| field                 | llm_only precision | llm_only recall | hybrid precision | hybrid recall |
|-----------------------|--------------------|-----------------|------------------|---------------|
| symptoms              | 1.00               | 1.00            | 1.00             | 1.00          |
| allergies_or_warnings | 1.00               | 1.00            | 1.00             | 1.00          |
| follow_up_actions     | 1.00               | 1.00            | 1.00             | 1.00          |
| medications           | 1.00               | 1.00            | 1.00             | 1.00          |
| dose_exact_match      | 1.00               |                 | 1.00             |               |

## Field misses (error analysis)

none

## Latency and estimated cost per note

| note    | attempts | latency_s | input_tok | output_tok | reasoning_tok | est_cost_usd | guardrail_actions | flags |
|---------|----------|-----------|-----------|------------|---------------|--------------|-------------------|-------|
| note_01 | 1        | 21.64     | 646       | 1200       | 1005          | 0.000327     | 0                 | 0     |
| note_02 | 1        | 59.20     | 652       | 3363       | 2986          | 0.000846     | 0                 | 1     |
| note_03 | 1        | 28.15     | 628       | 1491       | 1332          | 0.000396     | 0                 | 2     |
| note_04 | 1        | 17.81     | 630       | 932        | 713           | 0.000232     | 1                 | 2     |
| note_05 | 1        | 30.65     | 624       | 1688       | 1355          | 0.000443     | 1                 | 4     |
| total   | 5        | 157.45    | 3180      | 8674       | 7391          | 0.002243     | 2                 | 9     |
