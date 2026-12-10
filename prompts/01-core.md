Implement only the approved seisHaber core foundation.

Read AGENTS.md and docs/ARCHITECTURE.md.
Use feature/core.

Implement the shared collector contract, article schema,
HTTP client and necessary parsing utilities.

Do not implement source integrations, MySQL, scheduling
or future features.

Acceptance:
- Shared contract is clear and testable.
- HTTP timeouts and bounded retries work.
- Invalid records are handled correctly.
- Relevant tests and static checks pass.

Inspect the final diff and report actual results.
