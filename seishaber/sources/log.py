"""LOG RSS collector."""

from .rss import TurkishRSSCollector


class LogCollector(TurkishRSSCollector):
    source_id = "log"
    source_name = "LOG"
    feed_url = "https://www.log.com.tr/feed/"
