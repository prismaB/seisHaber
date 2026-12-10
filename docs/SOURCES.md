# News Sources

All sources are candidates until verified.

| Source | Method | Status |
|---|---|---|
| Cloudflare Blog | RSS | Pending verification |
| Cloudflare Changelog | RSS | Pending verification |
| Cloudflare Status | RSS | Pending verification |
| GitHub Blog | RSS | Skipped at owner request |
| GitHub Releases | Official API | Skipped at owner request |
| Hacker News | Official Firebase API | Verified 2026-12-10 |
| Python Insider | RSS | Pending verification |
| Hugging Face | RSS | Pending verification |
| Ars Technica | RSS | Pending verification |
| TechCrunch | RSS | Pending verification |
| Twitter/X | Official API | Deferred |

For every integration document the verified endpoint,
verification date, authentication requirements, access
limits and permitted data retention.

Do not bypass access restrictions.

## Hacker News

- API reference: [Official Hacker News API documentation](https://github.com/HackerNews/API).
- Base URL: `https://hacker-news.firebaseio.com/v0/`.
- Collector feeds: `topstories`, `newstories`, `beststories`, `askstories`, and `showstories`; item details use `item/<id>.json`.
- Authentication: none documented.
- Access limit: the official reference states that there is currently no rate limit. Top/new feeds return up to 500 IDs; Ask/Show feeds return up to 200. Collector pages are capped at 500 IDs and HTTP retries are bounded.
- Data handling: the collector stores the story title, submitted URL when present, source ID and publication timestamp. It does not fetch comment text. The common raw payload contains only `score` and `descendants` (comment count) when present. The API reference documents these fields but does not specify separate data-retention terms; confirm any expanded retention before storing full API records.
- Cursor: a feed-list offset for bounded pagination. Since feed order can change between passes, repeated collection may revisit or miss IDs across a moving page boundary; storage identity remains the stable Hacker News item ID.
