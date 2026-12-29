"""Build an offline dashboard from the committed aggregate research reports."""
import argparse
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def export_model(path, expected_hash):
    """Export only the verified XGBoost pipeline for complete feature vectors."""
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != expected_hash:
        raise ValueError('Model differs from the verified portfolio model')
    import joblib

    saved = joblib.load(io.BytesIO(payload))
    prep, classifier = saved['pipeline'].steps
    numeric, categorical = prep[1].transformers_[:2]
    scaler = numeric[1][-1]
    encoder = categorical[1][-1]
    booster = classifier[1].get_booster()
    config = json.loads(booster.save_config())['learner']
    base = json.loads(config['learner_model_param']['base_score'])[0]
    calibrator = saved['calibrator']
    return dict(fields=numeric[2], means=scaler.mean_.tolist(), scales=scaler.scale_.tolist(),
                categories={key: choices.tolist() for key, choices in zip(categorical[2], encoder.categories_)},
                trees=[json.loads(tree) for tree in booster.get_dump(dump_format='json')],
                base=base, slope=float(calibrator.coef_[0, 0]), intercept=float(calibrator.intercept_[0]))


def build(model=None):
    reports = ROOT / 'reports'
    portfolio = json.loads((reports / 'monthly_portfolios_2015.json').read_text())
    comparison = json.loads((reports / 'four_model_comparison.json').read_text())
    selected = json.loads((reports / 'selection_risk_2015.json').read_text())
    if selected['model_sha256'] != portfolio['model_sha256']:
        raise ValueError('Selection report describes a different model')
    base = selected['policies']['base']
    selection = dict(predicted=base['predicted_rate_capital_weighted'], observed=base['observed_rate_loan_weighted'],
                     loss_rates={name: row['loss_rate'] for name, row in selected['policies'].items()})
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
    scoring = export_model(model, portfolio["model_sha256"]) if model else None
    data = json.dumps(dict(months=months, models=models, selection=selection, scoring=scoring), allow_nan=False).replace('<', r'\u003c')
    template = Path(__file__).with_name('dashboard.html').read_text(encoding='utf-8')
    planner = ''
    if model:
        planner = '\n'.join(Path(__file__).with_name(script).read_text(encoding='utf-8')
                            for script in ('planner.js', 'assistant.js', 'review.js'))
    return template.replace('/*PLANNER*/', planner).replace('/*REPORT_DATA*/', data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--model', type=Path, help='Verified local selected.joblib for offline assessment')
    args = parser.parse_args()
    page = build(args.model)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as output:
        output.write(page)
