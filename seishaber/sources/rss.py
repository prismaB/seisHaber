"""Shared, bounded RSS metadata reader for Turkish publications."""

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import re
import xml.etree.ElementTree as ET

from seishaber.contracts import CollectedArticle, Collector, CollectorResult
from seishaber.http import HttpClient
from seishaber.parsing import clean_text, resolve_url

EXCLUDED_CATEGORIES = {"otomobil", "oto", "oyun", "eğlence", "magazin", "alışveriş", "kampanya", "fırsatlar", "galeri", "chip galeri", "forum", "spor", "sponsorlu", "reklam"}
EXCLUDED_TITLE = re.compile(r"\b(indirim|kampanya|çekiliş|hediye|fırsat|kupon|en ucuz|hangisi alınır|fiyat karşılaştırma|fiyat listesi|kaç tl|incelemesi?)\b", re.I)
AUTOMOTIVE_TITLE = re.compile(
    r"\b(?:araç plakası|motorlu taşıt(?:lar)? vergisi|sıfır araba fiyat\w*|elektrikli araç fiyat\w*|"
    r"otomobil\w*[^.!?]*girişi[^.!?]*yasaklan\w*|elektrikli motosiklet markası[^.!?]*iflas etti)\b",
    re.I,
)
ENTERTAINMENT_TITLE = re.compile(
    r"^\s*(?:sinemada bu hafta|bu hafta vizyonda)\s*:"
    r"|\bthe witcher\s*4\b[^.!?]*fragman\w*"
    r"|\bsinematik evren[^.!?]*tekil film\w*"
    r"|\bformula\s*1\s*,?[^.!?]*\bv\d+ motor\w*\s+(?:geri dön\w*|geç\w*)",
    re.I,
)
GAMING_TITLE = re.compile(r"\b(oyun ödülleri|game awards|gta 6|gta vi|oyun fragman\w*|epic games.t[e]? bu haftanın)\b", re.I)


def _local(tag):
    return tag.rsplit("}", 1)[-1].lower()


def _text(item, name):
    return next((clean_text(x.text) for x in item if _local(x.tag) == name), None)


def _texts(item, name):
    return [value for x in item if _local(x.tag) == name if (value := clean_text(x.text))]


def _published(item):
    value = _text(item, "pubdate") or _text(item, "published") or _text(item, "updated")
    if not value:
        return None
    try:
        date = parsedate_to_datetime(value)
        return date.astimezone(timezone.utc) if date.tzinfo else None
    except (TypeError, ValueError, OverflowError):
        return None


def exclusion_reason(title, categories):
    lowered = {category.casefold() for category in categories}
    if lowered & EXCLUDED_CATEGORIES:
        return "excluded_category"
    if EXCLUDED_TITLE.search(title):
        return "promotion_or_shopping"
    if AUTOMOTIVE_TITLE.search(title):
        return "unrelated_automotive"
    if ENTERTAINMENT_TITLE.search(title) or GAMING_TITLE.search(title):
        return "unrelated_entertainment"
    return None


class TurkishRSSCollector(Collector):
    """Read feed metadata only; source modules supply identity and URL."""

    source_id = ""
    feed_url = ""
    source_name = ""

    def __init__(self, *, http_client=None, max_entries=50):
        if not 1 <= max_entries <= 100:
            raise ValueError("max_entries must be between 1 and 100")
        self.http_client = http_client or HttpClient(timeout=10, max_retries=1)
        self.max_entries = max_entries
        self.last_stats = {"fetched": 0, "excluded": 0, "exclusion_reasons": {}}

    def collect(self, since=None, cursor=None):
        if cursor is not None:
            raise ValueError("RSS feeds do not support cursors")
        response = self.http_client.get(self.feed_url, headers={
            "User-Agent": "seisHaber/0.1", "Accept": "application/rss+xml, application/atom+xml, application/xml"})
        try:
            root = ET.fromstring(response.content)
        except ET.ParseError as exc:
            raise ValueError(f"Invalid RSS XML from {self.source_id}") from exc
        kind = _local(root.tag)
        if kind == "rss":
            channel = next((x for x in root if _local(x.tag) == "channel"), None)
            if channel is None:
                raise ValueError(f"RSS channel missing for {self.source_id}")
            items = [x for x in channel if _local(x.tag) == "item"]
        elif kind == "feed":
            items = [x for x in root if _local(x.tag) == "entry"]
        else:
            raise ValueError(f"Unsupported feed format for {self.source_id}")
        articles = []
        excluded = {}
        fetched = 0
        collected_at = datetime.now(timezone.utc)
        for item in items[:self.max_entries]:
            fetched += 1
            title = _text(item, "title")
            if not title:
                excluded["missing_title"] = excluded.get("missing_title", 0) + 1
                continue
            categories = _texts(item, "category")
            reason = exclusion_reason(title, categories)
            if reason:
                excluded[reason] = excluded.get(reason, 0) + 1
                continue
            link = _text(item, "link")
            if not link:
                link_element = next((x for x in item if _local(x.tag) == "link"), None)
                link = link_element.attrib.get("href") if link_element is not None else None
            try:
                url = resolve_url(self.feed_url, link) if link else None
            except ValueError:
                url = None
            if not url:
                excluded["missing_url"] = excluded.get("missing_url", 0) + 1
                continue
            published_at = _published(item)
            if since is not None and published_at is not None and published_at < since:
                continue
            guid = _text(item, "guid") or _text(item, "id")
            author = _text(item, "creator") or _text(item, "author")
            metadata = {"source_name": self.source_name, "language": "tr"}
            if author: metadata["author"] = author
            if categories:
                metadata["category"] = categories[0]
                metadata["tags"] = categories[1:]
            articles.append(CollectedArticle(
                source_id=self.source_id, source_item_id=guid if guid and len(guid) <= 512 else None,
                canonical_url=url, title=title, published_at=published_at,
                collected_at=collected_at, raw_payload=metadata))
        self.last_stats = {"fetched": fetched, "excluded": sum(excluded.values()), "exclusion_reasons": excluded}
        return CollectorResult(tuple(articles))
