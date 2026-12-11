# News sources

Verified on 2026-12-11 with bounded direct HTTP requests. Each enabled feed
returned HTTP 200, valid RSS, UTF-8 Turkish titles and published news links.
The collector stores title, original URL, publication time, available author and
category metadata, and source attribution. It does not retain descriptions,
full article bodies, RSS XML, or images because reuse rights have not been
confirmed for all publishers.

| Source | Verified feed | Entries observed | Default |
|---|---|---:|---|
| DonanımHaber | https://www.donanimhaber.com/rss/tum/ | 50 | enabled |
| Webtekno | https://www.webtekno.com/rss.xml | 50 | enabled |
| ShiftDelete.Net | https://shiftdelete.net/feed | 50 | enabled |
| Webrazzi | https://webrazzi.com/kategori/teknoloji/feed | 15 | enabled |
| CHIP Online | https://www.chip.com.tr/rss | 50 | disabled |
| LOG | https://www.log.com.tr/feed/ | 10 | disabled |
| Teknoblog | https://www.teknoblog.com/feed/ | 10 | disabled |
| Technopat | https://www.technopat.net/feed/ | HTTP 403 | disabled |

Webrazzi's general `https://webrazzi.com/feed/` also returned valid RSS with
20 entries, but its technology category feed is used to narrow scope.
Technopat's 403 response was respected; no bypass was attempted.

Simple category and title rules exclude promotions, shopping, unrelated cars,
entertainment and forum material. Exclusion counts and reasons appear in each
collection result. Feed metadata is not reliable enough for perfect topical
classification; review the rules when a publication changes categories.

[ShiftDelete.Net's reuse policy](https://shiftdelete.net/alinti-sartlari) and
[Webrazzi's terms](https://webrazzi.com/kullanim-kosullari/) demonstrate why
full text is not retained by default. Other publishers' specific retention
permission remains unverified.

Cloudflare Blog (`https://blog.cloudflare.com/rss`) was verified as RSS but is
disabled by default. Cloudflare Status and Changelog are no longer registered.
Hacker News, GitHub and Hugging Face collectors remain implemented and disabled
by default. Historical records from all sources remain in MySQL.
