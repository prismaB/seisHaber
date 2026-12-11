"""Direct command-line entry point for seisHaber."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


def main(argv=None):
    parser = argparse.ArgumentParser(description="Collect and inspect stored technology news.")
    actions = parser.add_mutually_exclusive_group()
    for name in ("collect", "sources", "list", "export", "status"):
        actions.add_argument(f"--{name}", action="store_true")
    parser.add_argument("--source", help="Registered source ID")
    parser.add_argument("--limit", type=int, default=None, help="Result limit (1-500)")
    parser.add_argument("--haber", type=int, help="Persistent MySQL article ID")
    args = parser.parse_args(argv)
    action = next((name for name in ("collect", "sources", "list", "export", "status")
                   if getattr(args, name)), None)
    if action is None:
        action = "haber" if args.haber is not None else "collect"
    if action == "export" and not args.source:
        parser.error("--export requires --source")
    if args.source and action not in {"collect", "list", "export"}:
        parser.error("--source requires collection, listing or export")
    if args.haber is not None and (args.haber < 1 or action != "haber"):
        parser.error("--haber requires a positive ID and cannot accompany this command")
    if args.limit is not None and (not 1 <= args.limit <= 500 or action != "list"):
        parser.error("--limit requires --list and a value from 1 to 500")
    try:
        from seishaber.services.collection import COLLECTORS, enabled_sources
        if args.source and args.source not in COLLECTORS and args.source != "cloudflare":
            parser.error(f"unknown source: {args.source}")
        if action == "sources":
            print("cloudflare (Cloudflare Blog)")
            for source in COLLECTORS:
                print(f"{source} {'enabled' if source in enabled_sources() else 'available'}")
        elif action == "collect":
            from seishaber.services.collection import collect_sources
            results = collect_sources(["cloudflare_blog"] if args.source == "cloudflare"
                                      else [args.source] if args.source else None)
            for result in results:
                print(json.dumps(result, ensure_ascii=False))
            return 1 if any(result["status"] == "failed" for result in results) else 0
        else:
            from seishaber.operations import open_repository
            with open_repository() as repository:
                if action == "list":
                    result = repository.list_articles(source_id=args.source,
                                                      source_ids=enabled_sources() if args.source is None else None,
                                                      limit=args.limit or 20)
                elif action == "haber":
                    result = repository.get_article(args.haber)
                    if result is None:
                        raise ValueError(f"Article {args.haber} does not exist")
                elif action == "status":
                    result = repository.status()
                else:
                    destination = Path(__file__).resolve().parent / "exports" / f"{args.source}.jsonl"
                    destination.parent.mkdir(exist_ok=True)
                    with NamedTemporaryFile(dir=destination.parent, delete=False) as output:
                        temporary = Path(output.name)
                    try:
                        count = repository.export_jsonl(args.source, temporary)
                        temporary.replace(destination)
                    finally:
                        temporary.unlink(missing_ok=True)
                    result = {"source": args.source, "count": count, "path": str(destination)}
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
