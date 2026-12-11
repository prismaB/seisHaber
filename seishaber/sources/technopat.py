"""Technopat RSS collector."""

from .rss import TurkishRSSCollector


class TechnopatCollector(TurkishRSSCollector):
    source_id = "technopat"
    source_name = "Technopat"
    feed_url = "https://www.technopat.net/feed/"
