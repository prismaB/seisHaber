# seisHaber

A modular technology news ingestion engine.

## Current scope

News collection, source-specific storage, MySQL
persistence, independent inspection, and Linux
automation.

## Engineering rules

- Prefer simple, explicit and maintainable code.
- Python is the default language.
- Other languages require concrete justification.
- Keep each news source in an independent module.
- Share HTTP, parsing and validation utilities.
- Keep collection and inspection independent.
- MySQL is the authoritative data store.
- Preserve original source attribution.
- Respect source access and content usage restrictions.
- Never invent endpoints, data or test results.
- Do not add unnecessary abstractions or dependencies.

## Workflow

- Read the task-specific prompt before implementation.
- Follow docs/ARCHITECTURE.md and docs/DECISIONS.md.
- Inspect Git status before editing.
- Work on the assigned feature branch.
- Do not modify unrelated modules.
- Do not change shared contracts without approval.
- Run relevant tests and inspect the final Git diff.
- Report actual results and unresolved limitations.
- Do not commit, push or merge without authorization.

## Out of scope

- Web dashboard
- AI integration
- Instagram automation
- Premature microservices

## Communication

Communicate with the project owner in Turkish.
Write code and technical documentation in English.
