# seisHaber

Collect Hacker News and Cloudflare stories, save them to MySQL, inspect
stored records and export source records as JSONL.

## Preview stories

Run from the repository root with Python 3.11 or later:

```sh
python3 -m seis_haber.collect --limit 5
python3 -m seis_haber.collect --source cloudflare_blog --limit 5
python3 -m seis_haber.collect --source github_blog --limit 5
python3 -m seis_haber.collect --source github_releases --limit 5
python3 -m seis_haber.collect --source huggingface_blog --limit 5
python3 -m seis_haber.collect --help
```

## Save and inspect

With an existing MySQL server, create a dedicated database and account with
permissions to migrate and write that database. In a terminal, prepare the
Python environment and enter the connection URL:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
read -rsp 'DATABASE_URL: ' DATABASE_URL
printf '\n'
export DATABASE_URL
```

Use the format `mysql+pymysql://USER:PASSWORD@HOST:3306/DATABASE`.
Percent encode any reserved URL characters in the password.

```sh
python -m alembic upgrade head
python -m seis_haber.collect --source hackernews --limit 5 --store
python -m seis_haber.collect --source cloudflare_blog --limit 5 --store
python -m seis_haber.inspect --limit 100
python -m seis_haber.inspect --limit 100 --reprocess
mkdir -p exports
python -m seis_haber.export hackernews exports/hackernews.jsonl
```

The export contains raw source records in insertion order. The inspection
command reports how many records it processed, accepted, marked as duplicates
or rejected. Manual collection performs one bounded source pass.

GitHub Releases defaults to the public `cli/cli` repository. Set
`SEISHABER_GITHUB_REPOSITORY=owner/repo` to select a different public
repository. The Releases API accepts up to 100 entries per request.
Replace `hackernews` in the export command with the source ID to export
only that source, for example `huggingface_blog`.

## Scheduler

```sh
python -m seis_haber.schedule
```

The scheduler runs in the foreground. Stop it with Ctrl+C and wait for
active jobs to finish. Update `config/scheduler.toml` for the desired cadence.
For Cloudflare Status polling, set `CLOUDFLARE_USER_AGENT` with an operator
contact URL or email. See [Scheduler](docs/SCHEDULER.md) and
[Development tasks](docs/TASKS.md).
