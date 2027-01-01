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
| allergies_or_warnings | 1.00               | 0.67            | 1.00             | 0.67          |
| follow_up_actions     | 1.00               | 1.00            | 1.00             | 1.00          |
| medications           | 1.00               | 1.00            | 1.00             | 1.00          |
| dose_exact_match      | 1.00               |                 | 1.00             |               |

## Field misses (error analysis)

- [llm_only] holdout_02 allergies_or_warnings: missed 'bradykardie'
- [hybrid] holdout_02 allergies_or_warnings: missed 'bradykardie'

## Latency and estimated cost per note

| note       | attempts | latency_s | input_tok | output_tok | reasoning_tok | est_cost_usd | guardrail_actions | flags |
|------------|----------|-----------|-----------|------------|---------------|--------------|-------------------|-------|
| holdout_01 | 1        | 4.96      | 621       | 300        | 0             | 0.000109     | 0                 | 1     |
| holdout_02 | 1        | 5.62      | 608       | 380        | 0             | 0.000098     | 0                 | 2     |
| holdout_03 | 1        | 3.52      | 626       | 213        | 0             | 0.000059     | 0                 | 0     |
| holdout_04 | 1        | 3.38      | 555       | 89         | 0             | 0.000055     | 0                 | 1     |
| total      | 4        | 17.48     | 2410      | 982        | 0             | 0.000322     | 0                 | 4     |
