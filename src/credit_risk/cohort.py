"""Export a private feature table from the fingerprinted LendingClub release."""
import argparse
import csv
import gzip
import io
import json
import math
import os
import tempfile
from collections import Counter
from functools import lru_cache
from pathlib import Path

from .audit import fingerprint, issue_month, partition

NUMERIC = ('loan_amnt', 'annual_inc', 'dti', 'delinq_2yrs', 'inq_last_6mths',
           'pub_rec', 'pub_rec_bankruptcies', 'open_acc', 'total_acc', 'revol_bal', 'revol_util')
CATEGORIES = ('purpose', 'emp_length', 'home_ownership')
FEATURES = NUMERIC + CATEGORIES + ('fico_midpoint', 'credit_age_months')
FIELDS = FEATURES + ('partition', 'issue_month', 'charge_off')
REQUIRED = set(NUMERIC + CATEGORIES + ('fico_range_low', 'fico_range_high', 'issue_d',
               'earliest_cr_line', 'loan_status', 'application_type', 'term'))
parse_month = lru_cache(maxsize=4096)(issue_month)


def numeric(value, field, counts):
    try:
        number = float(value)
        if math.isfinite(number) and number >= 0:
            return number
    except (ValueError, TypeError):
        pass
    counts[field] += 1
    return None


def transform(row, month, counts):
    values = {k: numeric(row[k], k, counts) for k in NUMERIC}
    for name in CATEGORIES:
        values[name] = row[name].strip()
        if not values[name]:
            counts[name] += 1
    low = numeric(row['fico_range_low'], 'fico_range_low', counts)
    high = numeric(row['fico_range_high'], 'fico_range_high', counts)
    if low is not None and high is not None and 300 <= low <= high <= 850:
        values['fico_midpoint'] = (low + high) / 2
    else:
        counts['fico_midpoint'] += 1
    first = parse_month(row['earliest_cr_line'])
    if first and first <= month:
        values['credit_age_months'] = (int(month[:4]) - int(first[:4])) * 12 + int(month[5:]) - int(first[5:])
    else:
        counts['credit_age_months'] += 1
    return values


def export(source, output, manifest):
    """Require a matching clean audit and reconcile every partition before publishing."""
    expected = json.loads(manifest.read_text())
    if not expected['complete_scan'] or expected['data_quality_blockers']:
        raise ValueError('A completed source audit without structural blockers is required')
    if output.exists() or output.suffixes[-2:] != ['.csv', '.gz']:
        raise ValueError('Choose a new .csv.gz output path')
    if fingerprint(source) != expected['source']['sha256']:
        raise ValueError('Input fingerprint differs from audited source')
    counts, splits = Counter(), {}
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=output.parent)
    os.close(fd)
    try:
        opener = gzip.open if source.suffix == '.gz' else open
        with (
            opener(source, 'rt', encoding='utf-8-sig', newline='') as src,
            open(name, 'wb') as raw,
            gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0, compresslevel=9) as compressed,
            io.TextIOWrapper(compressed, encoding='utf-8', newline='') as dst,
        ):
            reader = csv.reader(src)
            header = next(reader)
            indexes = {field: header.index(field) for field in REQUIRED}
            writer = csv.DictWriter(dst, fieldnames=FIELDS)
            writer.writeheader()
            for cells in reader:
                if not cells or cells[indexes['term']].strip() != '36 months':
                    continue
                status = cells[indexes['loan_status']]
                if status not in ('Fully Paid', 'Charged Off') or cells[indexes['application_type']] != 'Individual':
                    continue
                month = parse_month(cells[indexes['issue_d']])
                split = partition(month) if month else None
                if split:
                    values = transform({k: cells[i] for k, i in indexes.items()}, month, counts)
                    writer.writerow(dict(values, issue_month=month, partition=split, charge_off=int(status == 'Charged Off')))
                    splits.setdefault(split, Counter())[status] += 1
        if splits != expected['partitions']:
            raise ValueError('Export disagrees with audit partition counts')
        os.link(name, output)
    finally:
        Path(name).unlink(missing_ok=True)
    return {'source_sha256': expected['source']['sha256'], 'partitions': splits,
            'missing_or_invalid_counts': counts, 'features': FEATURES}


def verified_cohort_hash(path, comparison):
    """Accept only the recorded original export or its verified deterministic replay."""
    digest = fingerprint(path)
    if digest not in (comparison['cohort_sha256'], comparison.get('replay_cohort_sha256')):
        raise ValueError('Cohort differs from model comparison')
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'output', 'manifest'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(export(args.source, args.output, args.manifest), indent=2))


if __name__ == '__main__':
    main()
