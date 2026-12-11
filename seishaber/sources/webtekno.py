"""Webtekno RSS collector."""

from .rss import TurkishRSSCollector


class WebteknoCollector(TurkishRSSCollector):
    source_id = "webtekno"
    source_name = "Webtekno"
    feed_url = "https://www.webtekno.com/rss.xml"
