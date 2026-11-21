"""Command-line entry point for the research pipeline."""

import argparse
import csv
import json
import os
import sys
import tempfile
from pathlib import Path

from .audit import audit


def main(argv=None):
    parser = argparse.ArgumentParser(description='Integrated credit risk research tools')
    commands = parser.add_subparsers(dest='command', required=True)
    scan = commands.add_parser('audit', help='Audit a complete CSV or CSV.gz; writes aggregates only')
    scan.add_argument('input', type=Path)
    scan.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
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
