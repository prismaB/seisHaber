"""Run one manual Hacker News collection pass."""

import argparse
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
import sys
import tomllib

from collectors.hackernews import HackerNewsAPIError, HackerNewsCollector, HackerNewsConfig
from seishaber.parsing import clean_text


DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config" / "hackernews.toml"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch and print Hacker News stories.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--limit", type=int, help="Maximum number of item IDs to fetch (1–500).")
    parser.add_argument("--store", action="store_true", help="Save valid stories to MySQL using DATABASE_URL.")
    args = parser.parse_args(argv)

    try:
        with args.config.open("rb") as stream:
            settings = tomllib.load(stream)["hackernews"]
        config = HackerNewsConfig(**settings)
        if args.limit is not None:
            config = replace(config, limit=args.limit)
        result, invalid = HackerNewsCollector(config).collect_validated()
    except (HackerNewsAPIError, OSError, KeyError, TypeError, ValueError) as exc:
        print(f"Collection failed: {exc}", file=sys.stderr)
        return 1

    if args.store:
        try:
            inserted, rejected = _store(result.articles)
        except (ImportError, ValueError, RuntimeError) as exc:
            print(f"Storage failed: {exc}", file=sys.stderr)
            return 1
        print(f"New MySQL rows: {inserted}.", file=sys.stderr)
        if rejected:
            print(f"Records rejected by storage validation: {rejected}.", file=sys.stderr)

    for article in result.articles:
        title = clean_text(article.title) or article.title
        print(f"[HN {article.source_item_id}] {title!r}")
        if article.canonical_url:
            print(f"  {article.canonical_url!r}")
    print(f"Stories: {len(result.articles)}. Invalid records: {len(invalid)}.", file=sys.stderr)
    return 0


def _store(articles) -> tuple[int, int]:
    from sqlalchemy.exc import SQLAlchemyError

    from seis_haber.storage.database import make_engine
    from seis_haber.storage.repository import RawRecord, RawRecordRepository

    records = []
    rejected = 0
    for article in articles:
        record = RawRecord.from_article(article)
        try:
            record.validated()
        except ValueError as exc:
            print(f"Storage rejected item {record.source_item_id!r}: {exc}", file=sys.stderr)
            rejected += 1
        else:
            records.append(record)

    try:
        engine = make_engine()
        try:
            return RawRecordRepository(engine).store_many(records), rejected
        finally:
            engine.dispose()
    except SQLAlchemyError as exc:
        raise RuntimeError(
            f"{type(exc).__name__}. Check MySQL connectivity, permissions and migrations."
        ) from exc


if __name__ == "__main__":
    raise SystemExit(main())
