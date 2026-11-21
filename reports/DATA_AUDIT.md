# Full-file data audit — 2026-11-21

Executed with the active audit implementation, not copied from the preliminary report. The scan completed with exit status 0 and no listed identifier/date/empty-partition blockers.

| Check | Result |
| --- | ---: |
| CSV records | 2,260,701 |
| Non-loan summary/section rows | 33 |
| Distinct populated loan IDs | 2,260,668 |
| Columns | 151 |
| 36-month loans, 2012–2015 | 589,635 |
| Exact resolved statuses within that cohort | 589,488 |
| Excluded non-Individual applications | 239 |
| Individual resolved candidates before predictor validation | 589,249 |

The 33 non-loan rows comprise funding summary rows and one section heading. No missing or duplicated loan IDs were found. This does not establish unique borrowers.

## Chronological candidate partitions

| Partition | Fully Paid | Charged Off | Total |
| --- | ---: | ---: | ---: |
| development | 125,611 | 18,281 | 143,892 |
| calibration | 62,440 | 9,515 | 71,955 |
| validation | 77,815 | 12,800 | 90,615 |
| test | 240,698 | 42,089 | 282,787 |

These counts reproduce the proposal's 589,488 resolved candidates before the provisional Individual-only filter. They are not final modelling counts and do not establish historical label availability. No model fitting or model selection used these test-cohort outcomes.

## Provenance and reproduction

Source: `accepted_2007_to_2018Q4.csv.gz`, 392,582,231 bytes.

SHA-256: `55c16f75120f897683f02e7aabcf080d0e4a20c4832feb1d592cfa941bd62a2d`.

The machine-readable report records the full schema, all-column missing counts, ordered exclusions, source and implementation fingerprints, access time, partitions and retrospective cohort counts. Source records and IDs are absent from the report.

```bash
PYTHONPATH=src python -m credit_risk audit /path/to/accepted_2007_to_2018Q4.csv.gz --output reports/new_run.json
```

The code requires a new output path for each run. Access time changes between runs; substantive counts and fingerprints should reproduce for identical input and implementation.

## Limits

Feature-level range, missingness treatment and availability checks remain outstanding, so `model_ready` remains false. Forecasting remains disabled because historical outcome observability has not been established. Licence, data dictionary and snapshot date still require verification. No final-study predictive performance or portfolio returns were measured.
