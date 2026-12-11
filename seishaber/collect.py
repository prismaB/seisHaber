"""Run one manual collection pass for a selected source."""

import argparse
from collections.abc import Sequence
from dataclasses import replace
import os
from pathlib import Path
import sys
import tomllib

from seishaber.sources.cloudflare import CloudflareRSSCollector
from seishaber.sources.cloudflare_config import DEFAULT_CLOUDFLARE_FEEDS, DEFAULT_USER_AGENT
from seishaber.sources.github import GitHubBlogCollector, GitHubReleasesCollector
from seishaber.sources.hackernews import HackerNewsCollector, HackerNewsConfig
from seishaber.sources.huggingface import HuggingFaceBlogCollector
from seishaber.sources.donanimhaber import DonanimhaberCollector
from seishaber.sources.webtekno import WebteknoCollector
from seishaber.sources.shiftdelete import ShiftdeleteCollector
from seishaber.sources.webrazzi import WebrazziCollector
from seishaber.sources.technopat import TechnopatCollector
from seishaber.sources.chip import ChipCollector
from seishaber.sources.log import LogCollector
from seishaber.sources.teknoblog import TeknoblogCollector
from seishaber.operations import open_repository
from seishaber.parsing import clean_text


DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config" / "hackernews.toml"
CLOUDFLARE_FEEDS = {feed.source_id: feed for feed in DEFAULT_CLOUDFLARE_FEEDS}
TURKISH_COLLECTORS = {
    "donanimhaber": DonanimhaberCollector,
    "webtekno": WebteknoCollector,
    "shiftdelete": ShiftdeleteCollector,
    "webrazzi": WebrazziCollector,
    "technopat": TechnopatCollector,
    "chip": ChipCollector,
    "log": LogCollector,
    "teknoblog": TeknoblogCollector,
}
SOURCES = (*TURKISH_COLLECTORS, "hackernews", *CLOUDFLARE_FEEDS,
           "github_blog", "github_releases", "huggingface_blog")


def build_collector(source, *, config_path=DEFAULT_CONFIG, limit=None):
    if limit is not None and not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")
    if source in TURKISH_COLLECTORS:
        return TURKISH_COLLECTORS[source](max_entries=50 if limit is None else limit)
    if source == "hackernews":
        with config_path.open("rb") as stream:
            config = HackerNewsConfig(**tomllib.load(stream)["hackernews"])
        return HackerNewsCollector(config if limit is None else replace(config, limit=limit))

    entry_limit = 30 if limit is None else limit
    if source == "github_blog":
        return GitHubBlogCollector(limit=entry_limit)
    if source == "github_releases":
        return GitHubReleasesCollector(
            os.environ.get("SEISHABER_GITHUB_REPOSITORY", "cli/cli"),
            limit=min(entry_limit, 100),
        )
    if source == "huggingface_blog":
        return HuggingFaceBlogCollector(max_entries=entry_limit)

    return CloudflareRSSCollector(
        CLOUDFLARE_FEEDS[source],
        user_agent=os.environ.get("CLOUDFLARE_USER_AGENT", DEFAULT_USER_AGENT),
        max_entries=entry_limit,
    )


def collect_and_store(collector, repository, *, cursor=None):
    from seishaber.database.repository import RawRecord

    run_id = repository.start_run(collector.source_id)
    try:
        result, invalid = collector.collect_validated(cursor=cursor)
        records = []
        rejected = 0
        for article in result.articles:
            record = RawRecord.from_article(article)
            try:
                record.validated()
            except ValueError as exc:
                print(f"Storage rejected item {record.source_item_id!r}: {exc}", file=sys.stderr)
                rejected += 1
            else:
                records.append(record)
        inserted = repository.store_many(records)
    except Exception as exc:
        repository.finish_run(run_id, status="failed", error=type(exc).__name__)
        raise
    invalid_count = len(invalid) + rejected
    repository.finish_run(
        run_id, status="partial" if invalid_count else "succeeded",
        collected_count=len(records), invalid_count=invalid_count,
    )
    print(f"{collector.source_id}: {inserted} new MySQL rows, {invalid_count} invalid.", file=sys.stderr)
    return result, invalid


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=SOURCES, default="hackernews")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="Hacker News TOML path.")
    parser.add_argument("--limit", type=int, help="Maximum number of source entries to read (1–500).")
    parser.add_argument("--cursor", help="Continuation cursor from the previous source pass.")
    parser.add_argument("--store", action="store_true", help="Save valid stories to MySQL using DATABASE_URL.")
    args = parser.parse_args(argv)

    try:
        collector = build_collector(args.source, config_path=args.config, limit=args.limit)
        if args.store:
            with open_repository(exclusive=True) as (repository, _):
                result, invalid = collect_and_store(collector, repository, cursor=args.cursor)
        else:
            result, invalid = collector.collect_validated(cursor=args.cursor)
    except (ImportError, OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        print(f"Collection failed: {exc}", file=sys.stderr)
        return 1

    for article in result.articles:
        title = clean_text(article.title) or article.title
        print(f"[{article.source_id} {article.source_item_id or '-'}] {title!r}")
        if article.canonical_url:
            print(f"  {article.canonical_url!r}")
    print(f"Stories: {len(result.articles)}. Invalid source records: {len(invalid)}.", file=sys.stderr)
    if result.next_cursor is not None:
        print(f"Next cursor: {result.next_cursor!r}.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
