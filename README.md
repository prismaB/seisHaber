# seisHaber

seisHaber collects technology news metadata from independent sources. MySQL
stores original records, inspection results, and local extractive summaries.
Run `python main.py` to collect enabled sources; use the flags below to inspect
records, summarize articles, and export JSONL.

## Features and stack

Python 3.11+, SQLAlchemy, PyMySQL, Alembic and MySQL. Collectors use the Python
standard library for HTTP, RSS and JSON. Supported sources:

- Hacker News: `hackernews`
- Cloudflare: `cloudflare_blog`, `cloudflare_changelog`,
  `cloudflare_status_incidents`, `cloudflare_status_maintenance`
- GitHub: `github_blog`, `github_releases`
- Hugging Face Blog: `huggingface_blog`

```mermaid
flowchart LR
    A[RSS and APIs] --> B[Source collectors]
    B --> C[Collection service]
    C --> D[(MySQL raw records)]
    D --> E[Inspection command]
    E --> F[(MySQL inspection results)]
    D --> G[Source JSONL export]
```

| Path | Contents |
|---|---|
| `main.py` | Direct CLI entry point |
| `seishaber/sources/` | Independent source modules |
| `seishaber/database/` | MySQL connection, models, repository |
| `seishaber/services/`, `seishaber/ai/` | Collection and local summarization |
| `seishaber/inspection/`, `seishaber/scheduler/` | Existing inspection and scheduling |
| `config/`, `migrations/`, `tests/`, `docs/` | Configuration, schema, tests and notes |

Run all commands from the single project directory:

```bash
cd /home/prisma/Desktop/seisHaber
source .venv/bin/activate
export DATABASE_URL='mysql+pymysql://USER:PASSWORD@HOST:3306/DATABASE'
python main.py --help
python main.py --status
python main.py                  # collect enabled sources
```

## Linux setup

Install Python with venv support and a reachable MySQL server. Create a
dedicated database and a user with privileges to migrate and write that database.
From the repository root in Bash:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
read -rsp 'DATABASE_URL: ' DATABASE_URL; printf '\n'
export DATABASE_URL
python -m alembic upgrade head
```

Enter a URL in the form `mysql+pymysql://USER:PASSWORD@HOST:3306/DATABASE`.
Percent encode reserved characters in credentials. Collection previews need
internet access and Python only.

## Additional operator commands

```bash
python -m seishaber.collect --source hackernews --limit 5
python -m seishaber.collect --source cloudflare_blog --limit 5 --store
python -m seishaber.inspect --limit 100
python -m seishaber.inspect --limit 100 --reprocess
mkdir -p exports
python -m seishaber.export cloudflare_blog exports/cloudflare_blog.jsonl
```

Export writes stored raw records for the requested source. Use
`python -m seishaber.collect --help` for source choices and cursor options.
The optional foreground scheduler runs with `python -m seishaber.schedule`.

## Docker

Install Docker Engine with Compose v2. Copy the example and replace the two
placeholders with distinct random hexadecimal passwords. The database uses a
named volume and has no published port.

```bash
cp .env.example .env
chmod 600 .env
# Edit .env before continuing.
docker compose config
docker compose up -d db
docker compose build app
docker compose run --rm app python -m alembic upgrade head
docker compose run --rm app python main.py --collect --source hackernews
docker compose run --rm app python main.py --list
```

The app runs as a non-root user. The Compose configuration has been checked.
Container startup and restart persistence still need a runtime check. Keep the volume across restarts and reuse the
same database credentials. See [Docker startup order](https://docs.docker.com/compose/how-tos/startup-order/)
and the [official MySQL image](https://hub.docker.com/_/mysql).

## Environment and testing

- `DATABASE_URL`: MySQL URL for storage, migrations, inspection and export.
- `MYSQL_TEST_URL`: optional URL to a disposable MySQL database. The integration test clears tables in that schema.
- `SEISHABER_GITHUB_REPOSITORY`: public release repository (default `cli/cli`).
- `CLOUDFLARE_USER_AGENT`: set an operator contact for regular Status polling.
- `MYSQL_PASSWORD` and `MYSQL_ROOT_PASSWORD`: Compose initialization credentials. Linux commands use the shell environment.

```bash
python -m pip install pytest
python -m pytest -q
```

The MySQL integration test is skipped unless `MYSQL_TEST_URL` is set.

## Limitations and roadmap

Collection covers one bounded window per pass. Cursors are managed by the caller.
Records are deduplicated within a source and retain attribution. Sources store
metadata, and retention rules vary by source. GitHub's public API is rate
limited. The foreground scheduler is intended for one instance per database.

Future work includes repeatable deployment and restart checks, operational
monitoring, and persisted collection checkpoints. See [source notes](docs/SOURCES.md)
and [development tasks](docs/TASKS.md).

## Direct application commands

The supported entry point is `python main.py` (or `python3 main.py`). Install
`requirements.txt`, set `DATABASE_URL`, and apply `python3 -m alembic upgrade head`
before database commands. Compose remains optional for the Python process.

```bash
python main.py --help
python main.py --sources
python main.py                        # collect enabled sources
python main.py --collect --source hackernews
python main.py --collect --source cloudflare
python main.py --list --limit 20
python main.py --haber 1
python main.py --ai --haber 1
python main.py --ai --haber 1 --force
python main.py --ai --all --limit 20
python main.py --export --source cloudflare_blog
python main.py --status
```

Cloudflare feed IDs are `cloudflare_blog`, `cloudflare_changelog`,
`cloudflare_status_incidents`, and `cloudflare_status_maintenance`.
`config/sources.json` selects sources for the default collection pass.
Exports are written to `exports/<source>.jsonl`.

Summarization currently uses a conservative local extractive method. Retained
source metadata usually contains only a title; the output preserves that title,
flags verification, and does not claim additional facts or translate English
text. Gemini integration and the web interface are deferred.

The module commands above remain available for existing operator workflows;
`main.py` is the primary entry point. Historical feature worktrees live in
`.worktrees/` inside this project and are ignored by the main worktree.
