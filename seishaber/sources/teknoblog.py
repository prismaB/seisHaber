"""Teknoblog RSS collector."""

from .rss import TurkishRSSCollector


class TeknoblogCollector(TurkishRSSCollector):
    source_id = "teknoblog"
    source_name = "Teknoblog"
    feed_url = "https://www.teknoblog.com/feed/"
