"""CHIP Online RSS collector."""

from .rss import TurkishRSSCollector


class ChipCollector(TurkishRSSCollector):
    source_id = "chip"
    source_name = "CHIP Online"
    feed_url = "https://www.chip.com.tr/rss"
