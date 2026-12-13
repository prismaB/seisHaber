# V2 verification

## Executed on 2026-12-13, rerun after daemon recovery

An isolated MySQL 8.4 container (`seishaber-v2-review84`) uses tmpfs storage and localhost port 13307. Prisma migrations were applied only to this test database. Legacy backups and record counts are documented in MIGRATION.md. No legacy volume was mounted by these tests.

| Check | Result | Evidence |
| --- | --- | --- |
| Real API security integration | PASS | `verification/api-security.mjs`, 37 assertions |
| Persistent summary jobs | PASS | `verification/summary-jobs.ts`, actual MySQL |
| Actual API browser integration | PASS | `apps/web/test/browser.mjs`, installed Google Chrome driven by Playwright |
| Responsive screenshots | PASS | 1920×1080, 1440×900, 1280×800, 768×1024, 390×844 |
| Production dependency audit | PASS | Infrastructure task reported zero findings after dependency updates |
| Compose configuration | PASS | Infrastructure task used standalone Compose |
| Docker image build | NOT TESTED to completion | Final build was interrupted; inspect final build log before claiming success |
| Live X collection | NOT TESTED | Authorized credentials unavailable |
| Real summarization output | NOT TESTED | No eligible production provider configured |
| Production HTTPS configuration | NOT TESTED | Local development verification only |

API assertions cover anonymous rejection, correct/incorrect login, actual current user and roles, administrator restrictions, CSRF and foreign-origin rejection, pagination validation, logout invalidation, self-role rejection, viewer write rejection, user deactivation, reactivation, session revocation, source identity validation, accurate missing-credential errors and persisted activity. Cookie assertions verify issuance; cookie attributes require separate inspection.

Summary tests use an explicitly identified deterministic test provider, imported only by the verification script. They verify duplicate active-job rejection, completion, failed regeneration, and preservation of earlier completed results. No test provider is exposed in production configuration.

Browser tests verify actual login, all administrator pages, news detail, dialog Escape handling, absence of JavaScript page errors and no horizontal overflow on news at all five widths. Screenshots of login/news at all widths, news detail, summaries, sources, users, activity and settings are in `apps/web/screenshots/`. Desktop and mobile news screenshots were visually inspected after recovery. The sidebar is on the left at desktop width and collapses on mobile; profile information appears at upper-right. Mobile attribution/date visibility was fixed by keeping the source outside the truncated excerpt and rendering the timestamp on a separate row; the updated 390px screenshot was visually inspected. Official SEIS logo is absent and remains a required owner asset. These screenshots show clearly labelled test fixtures in an isolated database.

Three test accounts and explicitly labelled source/news/summary fixtures exist only in the isolated database. Credentials are in a private temporary file, never committed. Repeated tests add activity and test summary history; never run these scripts against production.

## Remaining verification limits

Persistent session expiration, concurrent last-administrator changes, collector pagination/deduplication through real database integration, provider rate-limit recovery, process restart recovery, production backup restoration and complete keyboard/accessibility coverage remain NOT TESTED. Passing local tests does not certify production security. Live integrations must remain unavailable until credentials and provider requirements are satisfied.
