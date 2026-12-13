# V2 data migration

On 2026-12-13, existing stopped MySQL containers `seis` and `seisHaber` were started for read-only inspection and backup. No legacy schema or records were changed.

`seis` contains the legacy database `seis`. Exact counts: 418 raw records, 3 summaries and 67 source runs. It also contains editorial groups, collection jobs, notes and source settings. Its persistent volume is `ee0bd4b35403dbce9e9e6579425d855125cc7292e7e278c8b7343d07087ad97f`.

`seisHaber` contains six historical test databases. Its persistent volume is `63be182b2704c1c3fbcdf818a3afe50368a6016e4105adc33c5816edfab54146`.

Backups were produced with mysqldump `--all-databases --single-transaction --routines --events --set-gtid-purged=OFF`. Files are ignored by Git, private mode 0600 in `backups/`:

- `legacy-seis-20261213.sql`: 3,996,355 bytes; SHA256 `b37a665a8544bfd2ad5dd904ebd0ba00299a29823d8f731195e45b2905bcd649`.
- `legacy-seisHaber-20261213.sql`: 3,869,695 bytes; SHA256 `dda511e86bb3176253d00a004666560373e4d7df47ffa2d05a89860ef597a62c`.

A dump succeeded, but a restore rehearsal is still required before production migration. Keep these backups outside the repository in protected storage. Backups contain confidential data.

V2 must use a separate schema or explicit V2 table mappings. Never reinterpret legacy RSS records as X posts. Do not run Prisma reset or drop legacy tables. Compose uses a separate named V2 volume seishaber-v2-mysql-data and MySQL 8.4. The legacy server reports MySQL 26.10.0; never mount its data directory into 8.4. Both original containers were returned to their stopped state after inspection and backup.
