"""Find the private files, rebuild the model if needed and run every loan-level check.

Written for a one-click notebook, and safe to rerun: finished steps are kept.
Only aggregate results go to the output folder. The loan table, source copy and
model stay in the private work folder.
"""
import argparse
import json
import os
import platform
import shutil
import sys
import traceback
import zipfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .audit import fingerprint
from .verify import compare

SOURCE_NAME = 'accepted_2007_to_2018Q4.csv.gz'


def say(message):
    print(message, file=sys.stderr, flush=True)


def files_under(root, suffixes):
    for folder, _, names in os.walk(root):
        for name in names:
            if name.lower().endswith(suffixes):
                yield Path(folder) / name


def find_source(root, work, expected):
    """Copy the audited source locally, looking inside zip downloads as well."""
    target = work / SOURCE_NAME
    if target.exists() and fingerprint(target) == expected['sha256']:
        return target
    seen = []
    for path in files_under(root, ('.gz', '.zip')):
        try:
            if path.suffix.lower() == '.zip':
                with zipfile.ZipFile(path) as archive:
                    for member in archive.infolist():
                        if member.file_size == expected['size_bytes']:
                            with archive.open(member) as src, target.open('wb') as dst:
                                shutil.copyfileobj(src, dst, 1024 * 1024)
                            if fingerprint(target) == expected['sha256']:
                                return target
                        elif 'accepted' in member.filename.lower():
                            seen.append(f'{path.name}: {member.filename} ({member.file_size:,} bytes)')
            elif path.stat().st_size == expected['size_bytes']:
                shutil.copyfile(path, target)
                if fingerprint(target) == expected['sha256']:
                    return target
            elif 'accepted' in path.name.lower():
                seen.append(f'{path.name} ({path.stat().st_size:,} bytes)')
        except (OSError, zipfile.BadZipFile) as error:
            seen.append(f'{path.name} (unreadable: {error})')
    target.unlink(missing_ok=True)
    detail = '\nSimilar files that do not match: ' + '; '.join(seen) if seen else ''
    raise FileNotFoundError(f"Could not find the audited {SOURCE_NAME} ({expected['size_bytes']:,} bytes) "
                            f'under {root}. Keep the original compressed file.{detail}')


def find_model(root, expected):
    """Match by fingerprint before anything is loaded."""
    for path in files_under(root, ('.joblib',)):
        if fingerprint(path) == expected:
            return path
    return None


def write(path, value):
    temporary = path.with_suffix('.part')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    temporary.replace(path)


def installed():
    found = {'python': platform.python_version()}
    for name in ('numpy', 'pandas', 'scikit-learn', 'scipy', 'xgboost-cpu'):
        try:
            found[name] = version(name)
        except PackageNotFoundError:
            found[name] = None
    return found


def run(search, work, output, reports):
    from . import (backtest, cohort, comparison, correction, evaluation, measured_rates, outcomes, portfolio,
                   rate_experiment, thesis_analysis)

    def read(name):
        return json.loads((reports / name).read_text(encoding='utf-8'))
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    output.mkdir(parents=True, exist_ok=True)
    manifest = reports / 'full_file_audit_2026_11_21.json'
    expected_model = read('monthly_portfolios_2015.json')['model_sha256']
    status = {'environment': installed(), 'steps': {}}

    say('Looking for the LendingClub file...')
    source = find_source(search, work, read(manifest.name)['source'])
    table = work / 'cohort.csv.gz'
    if not table.exists():
        say('Building the loan table...')
        cohort.export(source, table, manifest)
    status['cohort_sha256'] = fingerprint(table)

    say('Looking for the trained model...')
    model = find_model(search, expected_model) or find_model(work, expected_model)
    status['model'] = 'found' if model else 'rebuilt'
    if model is None:
        rebuilt = work / 'rebuilt'
        if not (rebuilt / 'comparison.json').exists():
            say('Model not found. Training the four classifiers again...')
            shutil.rmtree(rebuilt, ignore_errors=True)
            comparison.run(table, rebuilt)
        model = rebuilt / 'selected.joblib'
        report = json.loads((rebuilt / 'comparison.json').read_text())
        try:
            compare(read('four_model_comparison.json')['models'], report['models'], 'classification')
            status['rebuilt_metrics'] = 'match the published report'
        except ValueError as error:
            status['rebuilt_metrics'] = str(error)
    status['model_sha256'] = fingerprint(model)
    status['model_matches_published'] = status['model_sha256'] == expected_model

    def replay():
        """Confirm that the current code still reproduces every published monthly portfolio."""
        fresh = json.loads(json.dumps(portfolio.run(source, model, manifest)))
        compare(read('monthly_portfolios_2015.json'), fresh, 'portfolio')
        return {'published_portfolios_reproduced': True}

    steps = {'outcomes': lambda: outcomes.run(source, reports),
             'portfolio_replay': replay,
             'measured_rates': lambda: measured_rates.run(source, model, output / 'outcomes.json', reports),
             'correction': lambda: correction.run(source, model, output / 'outcomes.json', reports),
             'rate_experiment': lambda: rate_experiment.run(source, model, reports),
             'backtest': lambda: backtest.run(source, model, reports),
             'evaluation': lambda: evaluation.run(table, model, reports),
             'thesis_analysis': lambda: thesis_analysis.run(source, table, model, reports)}
    for name, step in steps.items():
        path = output / (name + '.json')
        if path.exists():
            status['steps'][name] = 'kept from an earlier run'
            continue
        say(f'Running {name}...')
        try:
            write(path, step())
            status['steps'][name] = 'done'
        except Exception as error:  # Each check is independent, so report and continue.
            traceback.print_exc()
            status['steps'][name] = f'failed: {type(error).__name__}: {error}'
    write(output / 'status.json', status)
    return status


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('search', type=Path, help='Folder to search for the source file and model')
    parser.add_argument('--work', type=Path, default=Path('artifacts/private'))
    parser.add_argument('--output', type=Path, default=Path('artifacts/results'))
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    args = parser.parse_args()
    try:
        result = run(args.search, args.work, args.output, args.reports)
    except (OSError, ValueError) as error:
        parser.exit(1, f'Stopped: {error}\n')
    print(json.dumps(result, indent=2))
    raise SystemExit(any(s.startswith('failed') for s in result['steps'].values()))
