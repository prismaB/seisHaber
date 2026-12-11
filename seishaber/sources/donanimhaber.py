"""DonanımHaber RSS collector."""

from .rss import TurkishRSSCollector


class DonanimhaberCollector(TurkishRSSCollector):
    source_id = "donanimhaber"
    source_name = "DonanımHaber"
    feed_url = "https://www.donanimhaber.com/rss/tum/"
