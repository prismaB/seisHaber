# Development Tasks

- [x] Architecture review (owner approved 2026-12-10; docs only, no application code)
- [x] Core contract and HTTP client (27 tests passed)
- [x] MySQL storage (10 tests passed; live MySQL integration skipped because `MYSQL_TEST_URL` is unavailable)
- [ ] Cloudflare module
- [ ] GitHub module (skipped at owner request)
- [x] Hacker News module (verified 2026-12-10; 19 source tests passed; live API check passed)
- [x] Inspection engine (reviewed; 8 inspection tests passed; SQL repository and live MySQL checks remain pending because SQLAlchemy is unavailable and Docker MySQL is deferred)
- [x] Scheduler (reviewed; 7 scheduler tests passed; single-process deployment limitation documented)
- [ ] Docker deployment
- [ ] Integration verification

A task is complete only after its acceptance criteria
have been verified and the changes reviewed.

Record the commit, tests, limitations and remaining
issues for each completed task.
