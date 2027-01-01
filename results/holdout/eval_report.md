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
| uncertainty_surfaced | PASS     | PASS   |
| medication_status    | PASS     | PASS   |

## Failures

none

## Field scores (keyword match against eval/expected_holdout.json)

| field                 | llm_only precision | llm_only recall | hybrid precision | hybrid recall |
|-----------------------|--------------------|-----------------|------------------|---------------|
| symptoms              | 1.00               | 1.00            | 1.00             | 1.00          |
| allergies_or_warnings | 1.00               | 0.33            | 1.00             | 0.33          |
| follow_up_actions     | 1.00               | 1.00            | 1.00             | 1.00          |
| medications           | 1.00               | 1.00            | 1.00             | 1.00          |
| dose_exact_match      | 1.00               |                 | 1.00             |               |

## Field misses (error analysis)

- [llm_only] holdout_02 allergies_or_warnings: missed 'bradykardie'
- [llm_only] holdout_03 allergies_or_warnings: missed 'ibuprofen'
- [hybrid] holdout_02 allergies_or_warnings: missed 'bradykardie'
- [hybrid] holdout_03 allergies_or_warnings: missed 'ibuprofen'

## Latency and estimated cost per note

| note       | attempts | latency_s | input_tok | output_tok | reasoning_tok | est_cost_usd | guardrail_actions | flags |
|------------|----------|-----------|-----------|------------|---------------|--------------|-------------------|-------|
| holdout_01 | 1        | 27.11     | 646       | 1584       | 1309          | 0.000390     | 0                 | 1     |
| holdout_02 | 1        | 39.70     | 633       | 2439       | 2020          | 0.000623     | 0                 | 2     |
| holdout_03 | 1        | 24.16     | 651       | 1267       | 1104          | 0.000343     | 0                 | 0     |
| holdout_04 | 1        | 4.87      | 580       | 158        | 91            | 0.000044     | 0                 | 1     |
| total      | 4        | 95.84     | 2510      | 5448       | 4524          | 0.001400     | 0                 | 4     |
