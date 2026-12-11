"""ShiftDelete.Net RSS collector."""

from .rss import TurkishRSSCollector


class ShiftdeleteCollector(TurkishRSSCollector):
    source_id = "shiftdelete"
    source_name = "ShiftDelete.Net"
    feed_url = "https://shiftdelete.net/feed"
