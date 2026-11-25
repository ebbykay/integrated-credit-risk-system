"""Review paired policy outcomes from the committed monthly research report."""

import json


def review(path, reference, scenario, month=None):
    with path.open(encoding='utf-8') as handle:
        report = json.load(handle)
    monthly = report['monthly']
    for name in (reference, scenario):
        if name not in report['scenario_overrides']:
            raise ValueError('Choose a policy from ' + ', '.join(report['scenario_overrides']))
    if month is not None and month not in monthly:
        raise ValueError('Choose an issue month from ' + ', '.join(sorted(monthly)))
    months = [month] if month else sorted(monthly)
    if not months:
        raise ValueError('No recorded issue months')
    policies = [[monthly[key][name] for key in months] for name in (reference, scenario)]
    lines = [
        f"XGBoost portfolio comparison | {months[0]} to {months[-1]}",
        f"Reference: {reference} | Comparison: {scenario}",
        f"{'Measure':<26} {'Reference':>14} {'Comparison':>14} {'Change':>14}",
    ]
    for key, label in [('count', 'Loans funded'), ('capital', 'Capital used (USD)'),
                       ('expected_loss', 'Expected loss (USD)'),
                       ('expected_net_value', 'Expected net value (USD)')]:
        a, b = [sum(row['portfolio'][key] for row in rows) for rows in policies]
        lines.append(f'{label:<26} {a:>14,.0f} {b:>14,.0f} {b-a:>+14,.0f}')
    counts = [sum(round(row['portfolio']['count'] * row['observed_charge_off_share_selected'])
                  for row in rows if row['portfolio']['count']) for rows in policies]
    a, b = counts
    lines.append(f'{"Observed charge-offs":<26} {a:>14,d} {b:>14,d} {b-a:>+14,d}')
    lines.append('Historical US loan pools. Dollar losses and net values are model estimates.')
    return '\n'.join(lines)
