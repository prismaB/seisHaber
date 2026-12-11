# seisHaber

- Run the application from the repository root with `python main.py` or `python3 main.py`.
- Keep `main.py` as a small argparse orchestration layer. Services expose callable functions independent of the CLI.
- Keep each news source in its own module; reuse shared HTTP, parsing, validation and MySQL code.
- Enable only verified Turkish technology RSS sources by default. Keep international sources disabled and exclude status or incident feeds.
- The management backend uses FastAPI and existing services. The React dashboard manages editorial state; keep API business logic independent of frontend tooling.
- Do not add AI, social publishing or server monitoring features.
- MySQL is authoritative. Preserve records, source attribution, access restrictions and UTC timestamps.
- Read the task prompt, `docs/ARCHITECTURE.md` and `docs/DECISIONS.md` before editing. Inspect Git status and work on the assigned branch.
- Run relevant tests and inspect the final diff. Do not commit, push, merge or make destructive database changes without authorization.
- Communicate with the owner in Turkish. Write code and technical documentation in English.
