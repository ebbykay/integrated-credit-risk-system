"""Rolling-origin forecasts of the monthly first-missed-payment rate.

Reads the aggregate output of credit_risk.outcomes. The rules were recorded in
docs/DECISIONS.md ("2026-12-30 forecasting specification") before this ran on
real loans. Each forecast uses only what was known at its origin, and covers
loans issued by then.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from .outcomes import month_name, month_number
from .vintage import MIN_AT_RISK, OBSERVATION_LAG, analyse, matrices

HORIZONS = (1, 3, 6)
LAGS = (4, 5, 6)  # Months from last payment until a charge-off is known.
PRIMARY = dict(horizon=3, lag=5)
MIN_FIT = 36
BLOCK = 6
REPLICATES = 10_000
SEED = 42
MODELS = ('last_value', 'age_only', 'autoregression', 'recent_average')
CANDIDATE = 'autoregression'


class History:
    """At-risk loans and events by issue month and calendar month."""

    def __init__(self, triangle):
        names, self.at_risk, self.default = matrices(triangle)
        self.issued = np.array([month_number(m) for m in names])
        self.loans = self.at_risk.max(1)
        self.ages = self.at_risk.shape[1]
        self.month = self.issued[:, None] + np.arange(self.ages)
        # Whoever leaves the book without defaulting has repaid.
        following = np.hstack([self.at_risk[:, 1:], np.zeros((len(names), 1))])
        self.repaid = self.at_risk - self.default - following
        self.repaid[:, 0] = 0

    def actual(self, target, origin):
        cells = (self.month == target) & (self.issued <= origin)[:, None]
        return self.default[cells].sum(), self.at_risk[cells].sum()


def hazards(events, exposure):
    """Event rate at each age. Ages not yet observed take the last observed rate."""
    rate, last = np.zeros(len(events)), 0.
    for age in range(1, len(events)):
        if exposure[age] > 0:
            last = events[age] / exposure[age]
        rate[age] = last
    return rate


def forecast(history, origin, horizon, lag):
    """Forecast one month from one origin, or None if history is too short."""
    known = origin - lag + 1  # The default month follows the last payment.
    seen = (history.month <= known) & (history.at_risk > 0)
    exposure = np.where(seen, history.at_risk, 0)
    default = hazards(np.where(seen, history.default, 0).sum(0), exposure.sum(0))
    repaid = hazards(np.where(seen, history.repaid, 0).sum(0), exposure.sum(0))

    months, index, raw = [], [], []
    for month in range(history.issued[0] + 1, known + 1):
        cells = (history.month == month) & seen
        at_risk, events = history.at_risk[cells].sum(), history.default[cells].sum()
        if at_risk >= MIN_AT_RISK and events:
            months.append(month)
            index.append(np.log(events / (history.at_risk * default)[cells].sum()))
            raw.append(events / at_risk)
    if len(months) < MIN_FIT or months[-1] != known or np.any(np.diff(months) != 1):
        return None

    # Age the known book forward to the target month. New loans start in full.
    target, step = origin + horizon, origin + horizon - known
    expected = book = 0.
    for i in np.flatnonzero(history.issued <= origin):
        age = target - history.issued[i]
        if age >= history.ages:
            continue
        start = max(known - history.issued[i], 0)
        if start:
            count = history.at_risk[i, start] - history.default[i, start] - history.repaid[i, start]
        else:
            count = history.loans[i]
        for a in range(start + 1, age):
            count *= 1 - default[a] - repaid[a]
        book += count
        expected += count * default[age]
    base = expected / book

    index = np.array(index)
    slope, intercept = np.polyfit(index[:-step], index[step:], 1)
    return dict(last_value=raw[-1], age_only=base,
                autoregression=base * np.exp(intercept + slope * index[-1]),
                recent_average=base * np.exp(index[-6:].mean()))


def bootstrap(change, rng):
    """Interval for a mean change, resampling blocks of consecutive months."""
    n = len(change)
    starts = rng.integers(0, n, (REPLICATES, -(-n // BLOCK)))
    rows = ((starts[:, :, None] + np.arange(BLOCK)) % n).reshape(REPLICATES, -1)[:, :n]
    return np.quantile(change[rows].mean(1), [.025, .975]).tolist()


def evaluate(history, last_target, horizon, lag):
    rows = []
    for origin in range(history.issued[0], last_target - horizon + 1):
        predicted = forecast(history, origin, horizon, lag)
        if predicted:
            defaults, at_risk = history.actual(origin + horizon, origin)
            rows.append(dict(origin=month_name(origin), target=month_name(origin + horizon),
                             at_risk=int(at_risk), observed=defaults / at_risk,
                             **{k: float(v) for k, v in predicted.items()}))
    observed = np.array([r['observed'] for r in rows])
    error = {m: np.abs(np.array([r[m] for r in rows]) - observed) for m in MODELS}
    rng = np.random.default_rng(SEED)
    change = {m: {b: dict(change=float((error[m] - error[b]).mean()),
                          interval_95pct=bootstrap(error[m] - error[b], rng))
                  for b in ('last_value', 'age_only')} for m in ('autoregression', 'recent_average')}
    return dict(horizon=horizon, lag=lag, forecasts=len(rows), first_target=rows[0]['target'],
                last_target=rows[-1]['target'], mean_observed=float(observed.mean()),
                mean_absolute_error={m: float(e.mean()) for m, e in error.items()},
                bias={m: float(np.mean([r[m] for r in rows]) - observed.mean()) for m in MODELS},
                change_in_error=change), rows


def run(outcomes):
    result = analyse(outcomes)
    if not result['gates']['forecasting_feasible']:
        return dict(gates=result['gates'], results=None)
    usable = [month_number(r['month']) for r in result['calendar'] if r['at_risk'] >= MIN_AT_RISK]
    history = History(outcomes['triangle'])
    results, primary = [], None
    for lag in LAGS:
        for horizon in HORIZONS:
            summary, rows = evaluate(history, usable[-1] - OBSERVATION_LAG, horizon, lag)
            results.append(summary)
            if dict(horizon=horizon, lag=lag) == PRIMARY:
                primary = dict(summary, monthly=rows)
    beats = {b: c['interval_95pct'][1] < 0 for b, c in primary['change_in_error'][CANDIDATE].items()}
    return dict(source_sha256=outcomes['source_sha256'], gates=result['gates'], candidate=CANDIDATE,
                decision=dict(beats=beats, forecasting_successful=all(beats.values())),
                primary=primary, results=results,
                bootstrap=dict(block_months=BLOCK, replicates=REPLICATES, seed=SEED))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('outcomes', type=Path, help='Output of credit_risk.outcomes')
    args = parser.parse_args()
    print(json.dumps(run(json.loads(args.outcomes.read_text())), indent=2, allow_nan=False))
