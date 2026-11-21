"""Streaming aggregate audit. Original records never appear in the report."""

import csv
import gzip
import hashlib
import re
import sqlite3
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

REQUIRED = ('id', 'issue_d', 'term', 'loan_status', 'application_type')
MONTHS = {m: i for i, m in enumerate(
    ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'), 1)}
PARTITIONS = ('development', 'calibration', 'validation', 'test')
EXCLUSIONS = ('summary_rows', 'missing_id', 'duplicate_id', 'invalid_issue_date',
              'outside_issue_period', 'other_term', 'other_status', 'other_application_type')


def issue_month(value):
    """Parse the source's locale-independent Mon-YYYY format strictly."""
    match = re.fullmatch(r'([A-Z][a-z]{2})-(\d{4})', value.strip())
    if not match or match[1] not in MONTHS or not 1900 <= int(match[2]) <= 2100:
        return None
    return f'{match[2]}-{MONTHS[match[1]]:02d}'


def partition(month):
    """Proposal partitions; dates are retrospective cohort boundaries."""
    if '2012-01' <= month <= '2013-12':
        return 'development'
    if '2014-01' <= month <= '2014-06':
        return 'calibration'
    if '2014-07' <= month <= '2014-12':
        return 'validation'
    if '2015-01' <= month <= '2015-12':
        return 'test'
    return None


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def audit(path, progress=None):
    """Scan every CSV row using bounded-memory counters and disk-backed ID checks.

    Only documented footer rows are excluded as summaries. Unknown malformed
    rows fail the audit. Duplicate IDs are counted globally, with first-row-wins
    candidate counting; any duplicates block downstream readiness.
    """
    path = Path(path)
    source_stat = path.stat()
    digest = fingerprint(path)
    counts = Counter({name: 0 for name in EXCLUSIONS})
    statuses, years, missing = Counter(), Counter(), Counter()
    splits = {name: Counter() for name in PARTITIONS}
    candidate_years, term_years = Counter(), Counter()
    monthly = {}
    total = 0
    opener = gzip.open if path.suffix.lower() == '.gz' else open
    with tempfile.TemporaryDirectory(prefix='credit-risk-audit-') as tmp:
        with sqlite3.connect(str(Path(tmp) / 'ids.sqlite')) as db:
            db.execute('CREATE TABLE ids (id TEXT PRIMARY KEY) WITHOUT ROWID')
            with opener(path, 'rt', encoding='utf-8-sig', newline='') as stream:
                reader = csv.reader(stream, strict=True)
                try:
                    header = next(reader)
                except StopIteration as exc:
                    raise ValueError('CSV is empty') from exc
                if len(set(header)) != len(header):
                    raise ValueError('CSV contains duplicate column names')
                absent = sorted(set(REQUIRED) - set(header))
                if absent:
                    raise ValueError('Missing required columns: ' + ', '.join(absent))
                indices = {name: header.index(name) for name in REQUIRED}
                missing_counts = [0] * len(header)
                for values in reader:
                    if not values or not any(v.strip() for v in values):
                        continue
                    total += 1
                    if len(values) != len(header):
                        raise ValueError(f'CSV record {total} has inconsistent column count')
                    for i, value in enumerate(values):
                        if not value.strip():
                            missing_counts[i] += 1
                    row = {name: values[i].strip() for name, i in indices.items()}
                    statuses[row['loan_status'] or 'MISSING'] += 1
                    month = issue_month(row['issue_d'])
                    years[month[:4] if month else 'MISSING_OR_INVALID'] += 1
                    if ((row['id'].startswith(('Total amount funded in policy code',
                                                'Total amount funded in policy:'))
                         or row['id'] == 'Loans that do not meet the credit policy')
                            and all(not v.strip() for v in values[1:])):
                        reason = 'summary_rows'
                    elif not row['id']:
                        reason = 'missing_id'
                    else:
                        cursor = db.execute('INSERT OR IGNORE INTO ids VALUES (?)', (row['id'],))
                        if cursor.rowcount == 0:
                            reason = 'duplicate_id'
                        elif month is None:
                            reason = 'invalid_issue_date'
                        elif partition(month) is None:
                            reason = 'outside_issue_period'
                        elif row['term'] != '36 months':
                            reason = 'other_term'
                        else:
                            term_years[month[:4]] += 1
                            if row['loan_status'] not in ('Fully Paid', 'Charged Off'):
                                reason = 'other_status'
                            else:
                                candidate_years[month[:4]] += 1
                                reason = ('other_application_type'
                                          if row['application_type'] != 'Individual' else None)
                    if reason:
                        counts[reason] += 1
                    else:
                        label = row['loan_status']
                        splits[partition(month)][label] += 1
                        monthly.setdefault(month, Counter())[label] += 1
                    if total % 100000 == 0:
                        db.commit()
                        if progress:
                            progress(total)
                missing.update(dict(zip(header, missing_counts)))
            unique_ids = db.execute('SELECT count(*) FROM ids').fetchone()[0]
    final_stat = path.stat()
    if (source_stat.st_size, source_stat.st_mtime_ns) != (final_stat.st_size, final_stat.st_mtime_ns):
        raise ValueError('Input changed during audit; rerun on a read-only source')
    eligible = sum(sum(c.values()) for c in splits.values())
    assert total == sum(counts.values()) + eligible
    blockers = [key for key in ('missing_id', 'duplicate_id', 'invalid_issue_date') if counts[key]]
    blockers += ['empty_' + name for name, c in splits.items() if not c]
    return {
        'schema_version': 1,
        'audit_implementation_sha256': fingerprint(Path(__file__)),
        'cohort_policy': '36-month; 2012-2015; exact resolved statuses; Individual; v1',
        'source': {'filename': path.name, 'size_bytes': source_stat.st_size, 'sha256': digest},
        'accessed_at_utc': datetime.now(timezone.utc).isoformat(),
        'complete_scan': True,
        'csv_rows': total,
        'column_count': len(header),
        'columns': header,
        'missing_value_definition': 'Empty or whitespace-only CSV cells; counts include summary rows',
        'missing_counts': dict(missing),
        'status_counts': dict(sorted(statuses.items())),
        'issue_year_counts': dict(sorted(years.items())),
        'distinct_nonempty_nonfooter_ids': unique_ids,
        'sample_flow': {'input_rows': total, 'excluded_in_order': dict(counts),
                        'eligible_before_predictor_validation': eligible},
        'term_36_month_counts_2012_2015': dict(sorted(term_years.items())),
        'resolved_36_month_counts_before_application_filter': dict(sorted(candidate_years.items())),
        'partitions': {name: dict(c) for name, c in splits.items()},
        'retrospective_cohorts': {month: dict(c) for month, c in sorted(monthly.items())},
        'data_quality_blockers': blockers,
        'model_ready': False,
        'forecasting': {'enabled': False, 'reason': 'Historical outcome observability has not been established'},
        'limitations': [
            'Candidate counts precede predictor range, availability and missingness checks.',
            'Individual applications only; joint applications excluded provisionally.',
            'Chronological cohorts are not an as-of historical deployment backtest.',
            'Loan identifiers do not establish unique borrowers.',
            'Source licence, data dictionary and snapshot date require verification.',
        ],
    }
