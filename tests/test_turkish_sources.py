"""Turkish RSS metadata and source registration checks."""

from seishaber.http import HttpResponse
from seishaber.collect import SOURCES, build_collector
from seishaber.services.collection import enabled_sources


class FeedHTTP:
    def get(self, url, *, headers=None):
        xml = """<rss><channel>
        <item><title>Yapay zekâ ve çip teknolojisinde gelişme</title>
        <link>https://example.com/haber/1</link><guid>one</guid>
        <pubDate>Fri, 11 Dec 2026 08:00:00 GMT</pubDate>
        <category>Teknoloji</category><description>Tam metin saklanmamalı</description></item>
        <item><title>Büyük indirim kampanyası</title>
        <link>https://example.com/haber/2</link></item>
        </channel></rss>""".encode("utf-8")
        return HttpResponse(200, {"Content-Type": "application/rss+xml"}, xml)


def test_each_turkish_source_is_independent_and_preserves_unicode():
    for source in ("donanimhaber", "webtekno", "shiftdelete", "webrazzi",
                   "technopat", "chip", "log", "teknoblog"):
        collector = build_collector(source)
        collector.http_client = FeedHTTP()
        result, invalid = collector.collect_validated()
        assert invalid == []
        assert len(result.articles) == 1
        article = result.articles[0]
        assert article.source_id == source
        assert "zekâ" in article.title
        assert article.raw_payload["language"] == "tr"
        assert "description" not in article.raw_payload
        assert collector.last_stats["fetched"] == 2
        assert collector.last_stats["excluded"] == 1


def test_default_sources_are_turkish_and_status_feeds_are_unregistered():
    assert all(source in SOURCES for source in enabled_sources())
    assert enabled_sources() == ["donanimhaber", "webtekno", "shiftdelete", "webrazzi"]
    assert "technopat" not in enabled_sources()
    assert "hackernews" not in enabled_sources()
    assert "cloudflare_blog" not in enabled_sources()
    assert not any("status" in source or "changelog" in source for source in SOURCES)


def test_turkish_feed_filters_observed_non_technology_stories_without_losing_technology():
    import xml.etree.ElementTree as ET

    excluded = (
        "Sinemada bu hafta: Dune 1 ve 2, Hayalet Şarkısı, Kadim Mavi (11 Aralık 2026)",
        "DC'de planlar değişiyor: Sinematik evren yerine tekil filmlere öncelik verilecek",
        "Çinli otomobillerin ABD’ye girişi 2042’ye kadar yasaklanıyor",
        "Toyota Aralık 2026 Fiyat Listesi, İndirimli Otomobiller ve Kredi Kampanyaları",
        "Harley-Davidson’ın elektrikli motosiklet markası LiveWire iflas etti",
        "Resmen onaylandı: Formula 1, 2030'da V8 motorlara geri dönüyor",
    )
    kept = (
        "Rivian otomobiller artık sizin yerinize kahve siparişi verebilecek",
        "Yerli yapay zeka TÜBİTAK Bilge kullanıma açıldı: DH farkıyla hemen ücretsiz deneyin!",
        "Formula 1 yayını için yeni telemetri sensörleri geliştirildi",
        "Otomobiller için geliştirilen batarya teknolojisi tanıtıldı",
        "Dijital sinemada kullanılan yeni görüntü işleme çipi tanıtıldı",
        "Unreal Engine'in gerçek zamanlı ışın izleme fragmanı yayınlandı",
    )
    feed = ET.Element("rss")
    channel = ET.SubElement(feed, "channel")
    for number, title in enumerate(excluded + kept):
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = title
        ET.SubElement(item, "link").text = f"https://example.com/haber/{number}"

    class RecordedTitlesHTTP:
        def get(self, url, *, headers=None):
            return HttpResponse(200, {"Content-Type": "application/rss+xml"}, ET.tostring(feed, encoding="utf-8"))

    collector = build_collector("donanimhaber")
    collector.http_client = RecordedTitlesHTTP()
    result, invalid = collector.collect_validated()
    assert not invalid
    assert tuple(article.title for article in result.articles) == kept
    assert collector.last_stats["excluded"] == len(excluded)
