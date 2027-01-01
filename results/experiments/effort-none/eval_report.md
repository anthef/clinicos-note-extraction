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
| follow_up_actions     | 1.00               | 0.83            | 1.00             | 0.83          |
| medications           | 1.00               | 1.00            | 1.00             | 1.00          |
| dose_exact_match      | 1.00               |                 | 1.00             |               |

## Field misses (error analysis)

- [llm_only] note_05 follow_up_actions: missed 'km-ct'
- [hybrid] note_05 follow_up_actions: missed 'km-ct'

## Latency and estimated cost per note

| note    | attempts | latency_s | input_tok | output_tok | reasoning_tok | est_cost_usd | guardrail_actions | flags |
|---------|----------|-----------|-----------|------------|---------------|--------------|-------------------|-------|
| note_01 | 1        | 5.63      | 621       | 194        | 0             | 0.000055     | 0                 | 0     |
| note_02 | 1        | 7.48      | 627       | 388        | 0             | 0.000131     | 0                 | 1     |
| note_03 | 1        | 6.25      | 603       | 181        | 0             | 0.000080     | 0                 | 2     |
| note_04 | 1        | 5.02      | 605       | 237        | 0             | 0.000093     | 0                 | 1     |
| note_05 | 1        | 7.07      | 599       | 240        | 0             | 0.000094     | 3                 | 6     |
| total   | 5        | 31.45     | 3055      | 1240       | 0             | 0.000452     | 3                 | 10    |
