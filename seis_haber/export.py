"""Export stored raw records for one source as JSONL."""

import argparse
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from seis_haber.operations import open_repository


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args(argv)
    temporary = None
    try:
        with open_repository() as repository:
            with NamedTemporaryFile(dir=args.destination.parent, delete=False) as file:
                temporary = Path(file.name)
            count = repository.export_jsonl(args.source, temporary)
        temporary.replace(args.destination)
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        print(f"Export failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    print(f"Exported {count} records to {args.destination}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
