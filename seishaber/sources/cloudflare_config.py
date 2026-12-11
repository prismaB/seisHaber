"""Cloudflare feed endpoint configuration."""

from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True, slots=True)
class CloudflareFeedConfig:
    """Configuration for one independently run Cloudflare RSS feed."""

    source_id: str
    feed_url: str

    def __post_init__(self) -> None:
        if not self.source_id or self.source_id != self.source_id.strip() or self.source_id.lower() != self.source_id:
            raise ValueError("source_id must be a non-empty lowercase identifier")
        parts = urlsplit(self.feed_url)
        if parts.scheme != "https" or not parts.netloc:
            raise ValueError("feed_url must be an absolute HTTPS URL")


DEFAULT_CLOUDFLARE_FEEDS = (
    CloudflareFeedConfig("cloudflare_blog", "https://blog.cloudflare.com/rss/"),
    CloudflareFeedConfig("cloudflare_changelog", "https://developers.cloudflare.com/changelog/rss/index.xml"),
    CloudflareFeedConfig("cloudflare_status_incidents", "https://www.cloudflarestatus.com/api/v3/incidents.rss"),
    CloudflareFeedConfig("cloudflare_status_maintenance", "https://www.cloudflarestatus.com/api/v3/maintenance.rss"),
)

DEFAULT_USER_AGENT = "seisHaber/0.1"
MAX_FEED_ENTRIES = 5000
