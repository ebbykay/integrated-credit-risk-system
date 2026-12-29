"""Check whether selected loans carried the risk the optimiser assumed.

Uses only the committed aggregate reports and the standard library. The reports
hold capital-weighted predictions and count-weighted outcomes for each selected
pool, so every comparison here inherits that difference in weighting. The
loan-level check in credit_risk.backtest uses matched weights.
"""
import argparse
import json
import random
from pathlib import Path

LOSS_RATE = 0.6  # Default adverse loss rate in credit_risk.portfolio.allocate.
SEED = 42
DRAWS = 10000


def break_even(capital, expected_loss, value, loss_rate):
    """Uniform charge-off rate at which a pool's estimated net value reaches zero.

    allocate() defines value = sum((1-p)*s) - expected_loss, where s is the net
    surplus if repaid. Treating loans within a pool as alike gives
    s = (value + expected_loss) / (1 - p).
    """
    predicted = expected_loss / (loss_rate * capital)
    surplus = (value + expected_loss) / (1 - predicted)
    return surplus / (surplus + loss_rate * capital)


def value_at(rate, capital, expected_loss, value, loss_rate):
    """Estimated net value if a pool charged off at the given uniform rate."""
    predicted = expected_loss / (loss_rate * capital)
    surplus = (value + expected_loss) / (1 - predicted)
    return (1 - rate) * surplus - rate * loss_rate * capital


def compare_pool(count, charged, capital, expected_loss, value, loss_rate):
    predicted = expected_loss / (loss_rate * capital)
    observed = charged / count
    return dict(loans=count, observed_charge_offs=charged, capital=capital,
                predicted_rate_capital_weighted=predicted, observed_rate_loan_weighted=observed,
                gap=observed - predicted, ratio=observed / predicted,
                break_even_rate=break_even(capital, expected_loss, value, loss_rate),
                expected_loss=expected_loss, loss_at_observed_rate=observed * loss_rate * capital,
                expected_net_value=value,
                net_value_at_observed_rate=value_at(observed, capital, expected_loss, value, loss_rate))


def month_bootstrap(rows, loss_rate):
    """Percentile interval for the gap, resampling issue months with replacement."""
    rng = random.Random(SEED)
    gaps = []
    for _ in range(DRAWS):
        draw = rng.choices(rows, k=len(rows))
        count, charged, capital, loss = [sum(r[i] for r in draw) for i in range(4)]
        gaps.append(charged / count - loss / (loss_rate * capital))
    gaps.sort()
    return [gaps[round(q * (DRAWS - 1))] for q in (.025, .975)]


def policy_check(report, name):
    loss_rate = report['scenario_overrides'][name].get('loss_rate', LOSS_RATE)
    rows, limits = [], []
    for policies in report['monthly'].values():
        row = policies[name]
        chosen = row['portfolio']
        if not chosen['count']:
            continue
        charged = round(chosen['count'] * row['observed_charge_off_share_selected'])
        rows.append((chosen['count'], charged, chosen['capital'], chosen['expected_loss'],
                     chosen['expected_net_value']))
        limits.append(row['loss_limit'])
    if not rows:
        raise ValueError('No funded loans under ' + name)
    result = compare_pool(*[sum(column) for column in zip(*rows)], loss_rate)
    return dict(result, loss_rate=loss_rate, gap_95pct=month_bootstrap(rows, loss_rate),
                loss_limit=sum(limits), months=len(rows),
                months_loss_limit_binding=sum(r[3] >= .999 * cap for r, cap in zip(rows, limits)),
                months_over_limit_at_observed_rate=sum(
                    r[1] / r[0] * loss_rate * r[2] > cap for r, cap in zip(rows, limits)))


def classification(comparison, partitions):
    """Metrics that follow exactly from published counts, plus a constant-probability baseline."""
    def rate(name):
        row = partitions[name]
        return row['Charged Off'] / (row['Charged Off'] + row['Fully Paid'])
    prior, actual = rate('development'), rate('test')
    constant = actual * (1 - actual) + (actual - prior) ** 2
    models = {}
    for name, detail in comparison['models'].items():
        test = detail['test']
        (tn, fp), (fn, tp) = test['confusion_matrix']
        models[name] = dict(
            brier=test['brier'], brier_skill=1 - test['brier'] / constant,
            gini=2 * test['roc_auc'] - 1, accuracy=(tn + tp) / (tn + fp + fn + tp),
            # KS is the maximum over all thresholds; one threshold gives a lower bound.
            ks_lower_bound=tp / (tp + fn) - fp / (tn + fp))
    return dict(constant_probability=prior, constant_brier=constant,
                majority_class_accuracy=1 - actual, models=models)


def analyse(reports):
    def read(name):
        return json.loads((reports / name).read_text(encoding='utf-8'))
    monthly = read('monthly_portfolios_2015.json')
    decisions = read('model_decisions.json')
    diagnostics = read('diagnostics_2015.json')
    comparison = read('four_model_comparison.json')
    audit = read('full_file_audit_2026_11_21.json')
    if not (monthly['source_sha256'] == decisions['source_sha256'] == audit['source']['sha256']
            and monthly['model_sha256'] == decisions['model_sha256'] == diagnostics['model_sha256']):
        raise ValueError('Reports come from different source data or models')
    keys = ('count', 'observed_charge_offs', 'capital', 'expected_loss', 'expected_net_value')
    return dict(
        source_sha256=monthly['source_sha256'], model_sha256=monthly['model_sha256'],
        weighting_note='Predicted rates weight loans by principal; observed rates weight loans equally.',
        approximation_note='Break-even rates and net values at the observed rate treat loans in a pool as alike.',
        cohort=dict(predicted=diagnostics['mean_prediction'], observed=diagnostics['observed'],
                    gap=diagnostics['observed'] - diagnostics['mean_prediction'],
                    ratio=diagnostics['observed'] / diagnostics['mean_prediction']),
        policies={name: policy_check(monthly, name) for name in monthly['scenario_overrides']},
        classifiers_base_policy={name: compare_pool(*[row[key] for key in keys], LOSS_RATE)
                                 for name, row in decisions['base_portfolios'].items()},
        classification=classification(comparison, audit['partitions']),
        bootstrap=dict(unit='issue month', replicates=DRAWS, seed=SEED))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    print(json.dumps(analyse(parser.parse_args().reports), indent=2, allow_nan=False))
