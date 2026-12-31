# Test report — 2026-12-30

Run on Linux with Python 3.12 and the versions in `requirements-replay.txt`. CI repeats every test on Python 3.10 and 3.12.

| Suite | Tests | Result |
|---|---:|---|
| Local workspace: access, reviews, revisions, case list | 17 | Passed |
| Research pipeline, risk engine, forecasts and dashboard logic | 68 | Passed |
| Full private workflow on synthetic loans | 3 | Passed |
| **Total** | **88** | **Passed** |

## What the tests establish

- Outcome fields are absent from the model's inputs.
- The optimiser matches exhaustive search on small cases and respects both limits.
- Simulated losses match exact formulas, and a known correlation is recovered.
- Loss severity, default timing and vintage counts match hand calculations.
- Committed reports can be regenerated from their inputs, including the forecast and vintage results.
- Forecasts ignore everything after the month known at the origin.
- Officers cannot read each other's records, and failed writes leave no partial data.

## Real-data run

The owner ran the notebook in Colab on 30 December with Python 3.13. All five steps finished, the source, cohort and model fingerprints matched, and the published portfolios were reproduced exactly. [Record](../reports/private_run_2026_12_30.json) A second run the same day added the measured-rates follow-up. It first confirmed that the original policy matched the published portfolios. A third run tested the correction for selected loans. Its uncorrected portfolios matched both earlier reports exactly.

## Browser checks

Chromium, run by hand. The case list was tested with synthetic records at 1280 and 375 pixels. With the real fitted model, the batch planner and risk review reproduced the README example, including the $514.22 limit and 93.37% retained value.

## Not tested

| Gap | Reason |
|---|---|
| Independent repeat of the Colab run | Run once |
| Windows, load, penetration and accessibility testing | Not attempted |
| Code coverage | Not measured |
