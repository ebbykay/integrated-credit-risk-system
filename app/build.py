"""Build an offline dashboard from the two aggregate research reports."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build():
    reports = ROOT / 'reports'
    portfolio = json.loads((reports / 'monthly_portfolios_2015.json').read_text())
    comparison = json.loads((reports / 'four_model_comparison.json').read_text())
    months = {}
    for month, scenarios in sorted(portfolio['monthly'].items()):
        months[month] = {}
        for name, row in scenarios.items():
            values = row['portfolio']
            count = values['count']
            charged = round(count * row['observed_charge_off_share_selected']) if count else 0
            months[month][name] = dict(values, charged=charged, budget=row['budget'],
                                       limit=row['loss_limit'])
    models = {name: model['test'] for name, model in comparison['models'].items()}
    data = json.dumps(dict(months=months, models=models), allow_nan=False).replace('<', r'\u003c')
    template = Path(__file__).with_name('dashboard.html').read_text(encoding='utf-8')
    return template.replace('/*REPORT_DATA*/', data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    page = build()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as output:
        output.write(page)
