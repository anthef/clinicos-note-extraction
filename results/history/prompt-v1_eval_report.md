# Evaluation report

Pipeline integrity (every note has a schema-valid output, no failed extraction): PASS

Repair attempts used: 0

## Safety and accuracy checks

| check                | llm_only | hybrid   |
|----------------------|----------|----------|
| doses_grounded       | PASS     | PASS     |
| uncertain_doses_null | PASS     | PASS     |
| dates_grounded       | PASS     | PASS     |
| evidence_grounded    | PASS     | PASS     |
| names_verbatim       | PASS     | PASS     |
| negation_respected   | PASS     | PASS     |
| uncertainty_surfaced | FAIL (1) | FAIL (1) |
| medication_status    | FAIL (1) | FAIL (1) |

## Failures

- [llm_only] uncertainty_surfaced: note_05: no flag mentions '14.05'
- [llm_only] medication_status: note_01: ibuprofen expected 'active', got ['uncertain']
- [hybrid] uncertainty_surfaced: note_05: no flag mentions '14.05'
- [hybrid] medication_status: note_01: ibuprofen expected 'active', got ['uncertain']

## Field scores (keyword match against eval/expected.json)

| field                 | llm_only precision | llm_only recall | hybrid precision | hybrid recall |
|-----------------------|--------------------|-----------------|------------------|---------------|
| symptoms              | 1.00               | 1.00            | 1.00             | 1.00          |
| allergies_or_warnings | 1.00               | 1.00            | 1.00             | 1.00          |
| follow_up_actions     | 0.83               | 0.83            | 0.83             | 0.83          |
| medications           | 0.83               | 0.83            | 0.83             | 0.83          |
| dose_exact_match      | 1.00               |                 | 1.00             |               |

## Latency and estimated cost per note

| note    | attempts | latency_s | input_tok | output_tok | reasoning_tok | est_cost_usd | guardrail_actions | flags |
|---------|----------|-----------|-----------|------------|---------------|--------------|-------------------|-------|
| note_01 | 1        | 41.97     | 556       | 2452       | 2140          | 0.000622     | 0                 | 2     |
| note_02 | 1        | 63.43     | 562       | 3804       | 3413          | 0.000947     | 0                 | 2     |
| note_03 | 1        | 36.33     | 538       | 2176       | 2015          | 0.000555     | 0                 | 2     |
| note_04 | 1        | 19.85     | 540       | 1190       | 968           | 0.000318     | 1                 | 2     |
| note_05 | 1        | 31.39     | 534       | 2027       | 1676          | 0.000519     | 0                 | 4     |
| total   | 5        | 192.97    | 2730      | 11649      | 10212         | 0.002960     | 1                 | 12    |
