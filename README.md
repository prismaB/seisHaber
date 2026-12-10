# seisHaber

seisHaber is a Python prototype for collecting technology news metadata from
independent sources. MySQL stores the original records and separately versioned
inspection results. Operators can preview a source, save a collection pass,
inspect stored records, and export a source as JSONL.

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
    B --> C[Validation and collection CLI]
    C --> D[(MySQL raw records)]
    D --> E[Inspection CLI]
    E --> F[(MySQL inspection results)]
    D --> G[Source JSONL export]
```

| Path | Contents |
|---|---|
| `collectors/` | Independent source modules |
| `seishaber/` | Shared article contract, HTTP and parsing helpers |
| `seis_haber/` | CLI, storage, inspection and foreground scheduler |
| `config/`, `migrations/` | Runtime settings and Alembic revisions |
| `tests/`, `docs/` | Tests, fixtures and operator documentation |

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

## CLI

```bash
python -m seis_haber.collect --source hackernews --limit 5
python -m seis_haber.collect --source cloudflare_blog --limit 5 --store
python -m seis_haber.inspect --limit 100
python -m seis_haber.inspect --limit 100 --reprocess
mkdir -p exports
python -m seis_haber.export cloudflare_blog exports/cloudflare_blog.jsonl
```

Export writes stored raw records for the requested source. Use
`python -m seis_haber.collect --help` for source choices and cursor options.
The optional foreground scheduler runs with `python -m seis_haber.schedule`.

## Docker

Install Docker Engine with Compose v2. Copy the example and replace the two
placeholders with distinct random hexadecimal passwords. The database uses a
named volume and has no published port.

```bash
cp .env.example .env
chmod 600 .env
# Edit .env before continuing.
docker compose config --quiet
docker compose up -d db
docker compose build app
docker compose run --rm app python -m alembic upgrade head
docker compose run --rm app python -m seis_haber.collect --source hackernews --limit 5 --store
docker compose run --rm app python -m seis_haber.inspect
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
