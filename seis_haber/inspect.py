"""Inspect previously stored records from the command line."""

import argparse
from collections import Counter
import sys

from seis_haber.inspection import InspectionEngine
from seis_haber.operations import open_repository


def inspect_records(repository, *, limit=100, reprocess=False):
    results = InspectionEngine(repository).run(limit=limit, reprocess=reprocess)
    counts = Counter(result.status for result in results)
    for result in results:
        if result.error:
            print(f"Raw record {result.raw_record_id}: {result.status} ({result.error})", file=sys.stderr)
    print(f"Processed: {len(results)}. Inspected: {counts['inspected']}. "
          f"Duplicates: {counts['duplicate']}. Invalid: {counts['invalid']}.")
    return counts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--reprocess", action="store_true", help="Include previously inspected rows.")
    args = parser.parse_args(argv)
    if args.limit < 1:
        parser.error("--limit must be positive")
    try:
        with open_repository(exclusive=True) as (repository, _):
            inspect_records(repository, limit=args.limit, reprocess=args.reprocess)
    except (ImportError, ValueError, RuntimeError) as exc:
        print(f"Inspection failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
