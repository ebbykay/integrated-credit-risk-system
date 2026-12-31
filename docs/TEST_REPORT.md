# Test report — 2026-12-29

Run on Linux with Python 3.12 and the versions in `requirements-replay.txt`. CI repeats every test on Python 3.10 and 3.12.

| Suite | Tests | Result |
|---|---:|---|
| Local workspace: access, reviews, revisions, case list | 17 | Passed |
| Research pipeline, risk engine and dashboard logic | 54 | Passed |
| Full private workflow on synthetic loans | 3 | Passed |
| **Total** | **74** | **Passed** |

## What the tests establish

- Outcome fields are absent from the model's inputs.
- The optimiser matches exhaustive search on small cases and respects both limits.
- Simulated losses match exact formulas, and a known correlation is recovered.
- Loss severity, default timing and vintage counts match hand calculations.
- Committed reports can be regenerated from their inputs.
- Officers cannot read each other's records, and failed writes leave no partial data.

## Browser checks

Chromium, run by hand. The case list was tested with synthetic records at 1280 and 375 pixels. With the real fitted model, the batch planner and risk review reproduced the README example, including the $514.22 limit and 93.37% retained value.

## Not tested

| Gap | Reason |
|---|---|
| Backtest, extended metrics, interest rate experiment, outcomes and vintages on real loans | Source file unavailable here |
| Full replay since the portfolio code was reorganised | Same. Allocations matched the earlier code on 40 random pools |
| The notebook inside Colab | Run locally with a stand-in for Drive, before the newest steps were added |
| Windows, load, penetration and accessibility testing | Not attempted |
| Code coverage | Not measured |
