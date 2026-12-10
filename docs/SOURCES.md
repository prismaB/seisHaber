# News Sources

All sources are candidates until verified.

| Source | Method | Status |
|---|---|---|
| Cloudflare Blog | RSS 2.0 | Verified 2026-12-10; public, no authentication; raw payload retention not verified (not stored) |
| Cloudflare Changelog | RSS 2.0 | Verified 2026-12-10; public, no authentication; raw payload retention not verified (not stored) |
| Cloudflare Status | RSS 2.0 incidents and maintenance | Verified 2026-12-10; public, no authentication; latest 50 per feed; identifiable User-Agent recommended; raw payload retention not verified (not stored) |
| GitHub Blog | RSS | Public metadata feed |
| GitHub Releases | Official REST API | Public releases for a configured repository |
| Hacker News | Official Firebase API | Verified 2026-12-10 |
| Python Insider | RSS | Pending verification |
| Hugging Face Blog | RSS | Verified public feed, includes community posts |
| Ars Technica | RSS | Pending verification |
| TechCrunch | RSS | Pending verification |
| Twitter/X | Official API | Deferred |

For every integration document the verified endpoint,
verification date, authentication requirements, access
limits and permitted data retention.

Do not bypass access restrictions.

## GitHub and Hugging Face

- GitHub Blog uses [the public RSS feed](https://blog.github.com/feed/). GitHub Releases uses the [list releases endpoint](https://docs.github.com/en/rest/releases/releases#list-releases) for a public repository. The default is `cli/cli`. Keep the repository and page size fixed when using the continuation cursor.
- Public REST requests are subject to [GitHub's rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api). The collector reports limiting responses so the caller can wait before trying again.
- Hugging Face uses [the public Blog RSS feed](https://huggingface.co/blog/feed.xml). A collection pass reads a configured number of recent entries. The feed has no continuation cursor.
- These sources retain item metadata. Article bodies, release notes and feed descriptions are outside this integration.

## Hacker News

- API reference: [Official Hacker News API documentation](https://github.com/HackerNews/API).
- Base URL: `https://hacker-news.firebaseio.com/v0/`.
- Collector feeds: `topstories`, `newstories`, `beststories`, `askstories`, and `showstories`; item details use `item/<id>.json`.
- Authentication: none documented.
- Access limit: the official reference states that there is currently no rate limit. Top/new feeds return up to 500 IDs; Ask/Show feeds return up to 200. Collector pages are capped at 500 IDs and HTTP retries are bounded.
- Data handling: the collector stores the story title, submitted URL when present, source ID and publication timestamp. It does not fetch comment text. The common raw payload contains only `score` and `descendants` (comment count) when present. The API reference documents these fields but does not specify separate data-retention terms; confirm any expanded retention before storing full API records.
- Cursor: a feed-list offset for bounded pagination. Since feed order can change between passes, repeated collection may revisit or miss IDs across a moving page boundary; storage identity remains the stable Hacker News item ID.

## Cloudflare verification details

Verified live with HTTP 200 and RSS XML on 2026-12-10:

- Blog: `https://blog.cloudflare.com/rss/`
- Changelog global feed: `https://developers.cloudflare.com/changelog/rss/index.xml`
- Status incidents: `https://www.cloudflarestatus.com/api/v3/incidents.rss`
- Status maintenance: `https://www.cloudflarestatus.com/api/v3/maintenance.rss`

The Changelog feed endpoint is linked from Cloudflare's official Available RSS
Feeds documentation. The Status API documentation says feed endpoints are
public and require no authentication; each Status RSS feed contains the latest
50 entries. It recommends polling its API rather than scraping status HTML and
sending an identifiable User-Agent with a contact URL or email. The Blog and
Changelog feeds required no authentication in live verification; no published
polling limit was found for them. The collector sends an identifiable
`seisHaber/0.1` User-Agent and leaves polling cadence to the external scheduler.
The configurable `user_agent` should include an operator contact URL or email
before frequent Status API polling; no project contact value was available to
set as a default.

The collector retains only source item ID, canonical URL, title and publication
time. It does not retain RSS descriptions or the original feed payload because
source-specific raw payload retention permission has not been verified.
