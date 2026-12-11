"""Webrazzi RSS collector."""

from .rss import TurkishRSSCollector


class WebrazziCollector(TurkishRSSCollector):
    source_id = "webrazzi"
    source_name = "Webrazzi"
    feed_url = "https://webrazzi.com/kategori/teknoloji/feed"
