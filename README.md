# seisHaber

seisHaber collects Turkish technology news and stores source-attributed records
in MySQL. The root `main.py` is the direct command-line entry point. The
collection service can also be called from a future FastAPI backend; the React dashboard consumes the local FastAPI backend.

## Sources

Enabled by default: DonanımHaber, Webtekno, ShiftDelete.Net and Webrazzi.
Technopat is registered but disabled because its candidate RSS feed returned
HTTP 403. CHIP Online, LOG, Teknoblog and the existing international collectors
remain available for explicit runs only. Cloudflare supports its Blog feed
only. See [source verification](docs/SOURCES.md).

Feeds provide original titles, URLs, publication dates and sometimes author or
category metadata. Descriptions and complete article text are not retained
until reuse permission is established. Filtering excludes clear promotions,
shopping, unrelated car and entertainment items. Existing MySQL records are
preserved, including records from previously enabled sources.

## Run from the project directory

```bash
cd /home/prisma/Desktop/seisHaber
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export DATABASE_URL='mysql+pymysql://USER:PASSWORD@HOST:3306/DATABASE'
python -m alembic upgrade head
python main.py --sources
python main.py                         # collect all enabled sources
python main.py --collect --source webtekno
python main.py --list --limit 20
python main.py --list --source donanimhaber
python main.py --haber 1
python main.py --status
```

Use the existing MySQL database in `DATABASE_URL`; do not recreate it. The
migration command applies only missing revisions. Source IDs are displayed by
`--sources`. `--list` defaults to enabled sources, while `--haber ID` can still
retrieve a historical record from a disabled source.

## Project layout

| Path | Purpose |
|---|---|
| `main.py` | argparse entry point |
| `seishaber/sources/` | Independent source collectors and shared RSS reader |
| `seishaber/services/collection.py` | Callable collection service |
| `seishaber/database/` | MySQL models and repository |
| `config/sources.json` | Enabled sources |
| `migrations/` | Database revisions |
| `tests/` | Focused checks |

The existing Docker Compose configuration remains available for MySQL. Python
can run natively with the same `DATABASE_URL`. The management API and React dashboard run locally.

## Tests

```bash
python -m pip install pytest
python -m pytest -q
```

The MySQL integration test requires a disposable `MYSQL_TEST_URL` and otherwise
skips. Do not point that test at the production database because it clears its
test tables.

## Local management API

Install the API dependencies from `requirements.txt` in the same virtual
environment, set `DATABASE_URL`, and apply `python -m alembic upgrade head`.
The management API binds to localhost by default:

```bash
cd /home/prisma/Desktop/seisHaber
source .venv/bin/activate
python -m pip install -r requirements.txt
export DATABASE_URL='mysql+pymysql://USER:PASSWORD@HOST:3306/DATABASE'
python -m alembic upgrade head
export SEISHABER_EDITOR_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
python -m api.server
```

Optional `API_PORT` defaults to `8000`. `FRONTEND_ORIGIN` defaults to
`http://localhost:5173` and is the only allowed browser origin. Keep the API
bound to loopback for local editing. Run one API worker; collection jobs are
serialized and same-source overlap is rejected.

Store the generated editor token in a secret manager for reuse across server
restarts. The token grants the editor role and is supplied as
`Authorization: Bearer <token>`. A missing or malformed server token disables
editor endpoints while public reads remain available. Keep this shared
credential out of shell history, repository files, logs and all `VITE_*`
variables. Use HTTPS wherever requests leave loopback. Rotate the server
token to revoke the previous one.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Database health and article count |
| GET | `/api/articles` | Public approved articles from enabled sources; `page`, `page_size`, `search`, `source` |
| GET | `/api/articles/{id}` | Public article detail; hidden articles return 404 |
| GET | `/api/sources` | Enabled sources for public filtering |
| GET | `/api/admin/session` | Verify editor access |
| GET | `/api/admin/articles` | Editor article list with full editorial filters |
| GET | `/api/admin/articles/{id}` | Editor article detail across all statuses |
| GET | `/api/admin/sources` | All registered sources and stored enabled states |
| PATCH | `/api/articles/{id}/saved` | `{"saved": true}` or `false` |
| PATCH | `/api/sources/{id}` | `{"enabled": true}` or `false`; respected by `main.py` |
| POST | `/api/collect` | `{"source": "webtekno"}` or an empty body for all enabled sources; returns job ID |
| GET | `/api/runs` | API jobs and historical per-source collection runs |
| GET | `/api/runs/{id}` | An API job and its per-source results |

Saved state, collection, run history, source settings, editorial data, notes
and groups require editor access. The API reuses the existing collection service and MySQL repository. It does
not implement a frontend. Historical records and tables are retained.

## Editorial dashboard

Start the API as above, then run the existing React application:

```bash
cd /home/prisma/Desktop/seisHaber/dashboard
npm ci
npm run dev
```

Open `http://127.0.0.1:5173/admin` and enter the server editor token. Editors can filter by editorial status,
category and tag; update one or many statuses; manage notes; view approved and
archived articles; and review or manually create article groups. Group
suggestions are generated on demand from title terms and publication proximity.
They are never automatically confirmed. Original records remain intact.

The non-destructive `0004_editorial` migration adds editorial fields and note
and group tables. `NEW` is the default for existing and newly collected records.
