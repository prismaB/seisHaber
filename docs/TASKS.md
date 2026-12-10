# Development Tasks

- [x] Architecture review (owner approved 2026-12-10; docs only, no application code)
- [x] Core contract and HTTP client (27 tests passed)
- [x] MySQL storage (11 tests passed, including live migration, duplicate handling and JSONL export on MySQL 26.10.0)
- [x] Cloudflare module (13 tests passed and 4 feeds verified live)
- [x] GitHub Blog and Releases (verified against public endpoints and MySQL)
- [x] Hugging Face Blog (verified against public RSS and MySQL)
- [x] Source isolation and JSONL (eight sources yielded 24 unique rows over two passes; second passes added no rows; MySQL rejected a direct duplicate insert)
- [x] Hacker News module (verified 2026-12-10; 19 source tests passed; live API check passed)
- [x] Manual Hacker News collection with optional MySQL storage (live check inserted 5 rows on the first pass and 0 on the second)
- [x] Inspection engine (reviewed; live MySQL inspection and reprocessing verified for 5 Hacker News records and 1 test record, with no extra normalized rows)
- [x] Scheduler (foreground command wired to collection, inspection, failure reporting and interrupted-run recovery)
- [ ] Docker deployment (paused at owner request)
- [x] Integration verification (live MySQL: 15 new stories across five feeds, 16 rows inspected including a test fixture, stable reprocessing, JSONL export, scheduler recovery, writer lock and SIGTERM verified)

A task is complete only after its acceptance criteria
have been verified and the changes reviewed.

Record the commit, tests, limitations and remaining
issues for each completed task.
