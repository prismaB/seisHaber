# News Sources

All sources are candidates until verified.

| Source | Method | Status |
|---|---|---|
| Cloudflare Blog | RSS 2.0 | Verified 2026-12-10; public, no authentication; raw payload retention not verified (not stored) |
| Cloudflare Changelog | RSS 2.0 | Verified 2026-12-10; public, no authentication; raw payload retention not verified (not stored) |
| Cloudflare Status | RSS 2.0 incidents and maintenance | Verified 2026-12-10; public, no authentication; latest 50 per feed; identifiable User-Agent recommended; raw payload retention not verified (not stored) |
| GitHub Blog | RSS | Pending verification |
| GitHub Releases | Official API | Pending verification |
| Hacker News | Official API | Pending verification |
| Python Insider | RSS | Pending verification |
| Hugging Face | RSS | Pending verification |
| Ars Technica | RSS | Pending verification |
| TechCrunch | RSS | Pending verification |
| Twitter/X | Official API | Deferred |

For every integration document the verified endpoint,
verification date, authentication requirements, access
limits and permitted data retention.

Do not bypass access restrictions.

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
