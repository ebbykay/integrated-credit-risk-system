"""Command-line entry point for the research pipeline."""

import argparse
import csv
import json
import os
import sys
import tempfile
from pathlib import Path

from .audit import audit
from .review import review


def main(argv=None):
    parser = argparse.ArgumentParser(description='Integrated credit risk research tools')
    commands = parser.add_subparsers(dest='command', required=True)
    scan = commands.add_parser('audit', help='Audit a complete CSV or CSV.gz; writes aggregates only')
    scan.add_argument('input', type=Path)
    scan.add_argument('--output', type=Path, required=True)
    compare = commands.add_parser('review', help='Compare two recorded XGBoost portfolio policies')
    compare.add_argument('scenario', help='Policy to compare against the reference')
    compare.add_argument('--reference', default='base')
    compare.add_argument('--month', help='Issue month, e.g. 2015-01 (default: all months)')
    compare.add_argument('--report', type=Path, default=Path('reports/monthly_portfolios_2015.json'))
    args = parser.parse_args(argv)
    if args.command == 'review':
        try:
            print(review(args.report, args.reference, args.scenario, args.month))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f'Review failed: {exc}', file=sys.stderr)
            return 1
        return 0
    if args.output.resolve() == args.input.resolve():
        parser.error('Output must not overwrite the source dataset')
    if args.output.exists():
        parser.error('Output already exists; choose a new run filename')
    try:
        report = audit(args.input, progress=lambda n: print(f'Scanned {n:,} rows', file=sys.stderr))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile('w', dir=args.output.parent, delete=False,
                                         encoding='utf-8') as handle:
            temporary = Path(handle.name)
            json.dump(report, handle, indent=2, allow_nan=False)
            handle.write('\n')
        try:
            # Atomic creation without overwriting a report created by another process.
            os.link(temporary, args.output)
        finally:
            temporary.unlink(missing_ok=True)
        print(f'Audit saved: {args.output}')
        return 2 if report['data_quality_blockers'] else 0
    except (OSError, ValueError, csv.Error, EOFError) as exc:
        print(f'Audit failed: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
