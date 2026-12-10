# Manual collection

Run from the repository root:

```sh
python3 -m seis_haber.collect --limit 5
python3 -m seis_haber.collect --source cloudflare_blog --limit 5
```

For MySQL storage, install the packages in `requirements.txt` into a virtual
environment. Set `DATABASE_URL` in your shell to a
`mysql+pymysql://` URL for a dedicated database and account. Keep credentials
out of the repository. In the activated environment, run:

```sh
python -m alembic upgrade head
python -m seis_haber.collect --limit 5 --store
```

The collector runs one pass. It prints the number of new rows and retains the
first stored payload when the same Hacker News item appears again. Use a
separate database for `MYSQL_TEST_URL` because the integration test clears
tables in that database.

See the [operator setup](../README.md) for inspection, JSONL export and
foreground scheduling.
