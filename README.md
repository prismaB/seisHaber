# seisHaber V2

Türkçe kurulum, ilk yönetici oluşturma, kullanıcı yönetimi ve şematik dosya rehberi: [Kullanım rehberi](docs/KULLANIM_REHBERI.md).

Private Turkish editorial workspace for authorized SEIS University Club IT members. V2 uses a pnpm workspace with NestJS, Prisma/MySQL and React/Vite. The approved UI follows Linear's compact dark application layout. There is no public registration or public news feed.

## Structure

- `apps/api`: authentication, editorial API, official X collection and Prisma schema.
- `apps/web`: protected React workspace and administration pages.
- `infra`: same-origin nginx reverse proxy.
- `docs/MIGRATION.md`: inspected legacy schema, counts and backup evidence.
- `docs/VERIFICATION.md`: executed checks and remaining limitations.

## Configuration and installation

Use Node.js 22.12+ and pnpm 10.27.0. From the repository root:

```sh
corepack pnpm install --frozen-lockfile
cp .env.example .env
```

Replace every placeholder. Generate independent random database passwords and a session secret of at least 32 characters, for example with `openssl rand -hex 32`. Percent-encode database credentials in `DATABASE_URL`. Credentials remain server-side. Root `.env` is intended for Docker Compose; native commands require those values in the process environment.

## Docker

```sh
docker compose up -d --build
docker compose exec api pnpm db:migrate
```

MySQL is private to the Compose network. Open `http://localhost:8080`. Compose uses the dedicated `seishaber-v2-mysql-data` volume. Never select a legacy volume from a newer MySQL version. Do not use `down -v` against retained data. Run migrations only after schema inspection and a verified backup; startup never performs a database reset.

## Native development

Point `DATABASE_URL` to an accessible MySQL server using `127.0.0.1` rather than the Docker-only `db` hostname. Set `WEB_ORIGIN=http://127.0.0.1:5173` and a valid `SESSION_SECRET` in the shell environment. Then:

```sh
corepack pnpm db:generate
corepack pnpm db:migrate
corepack pnpm dev
```

Vite runs at `127.0.0.1:5173` and proxies `/api` to NestJS at `127.0.0.1:3000`. Initialize the first administrator using environment variables in your shell: `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME` and `ADMIN_POSITION`, then run `corepack pnpm --filter @seishaber/api admin:init`. Avoid placing actual passwords in shell history. The command rejects initialization when an active administrator already exists. No default credentials are provided.

## Verification

```sh
corepack pnpm lint
corepack pnpm typecheck
corepack pnpm test
corepack pnpm build
```

`lint` currently runs the strict TypeScript static checks. Actual browser and API test results, including fixture and live integration distinctions, belong in `docs/VERIFICATION.md`. Do not infer production security from compilation or unit tests alone.

## Integrations and limitations

Ars Technica All News (https://arstechnica.com/feed/) is the only active feed. The scheduler checks every minute and collects hourly. Run `corepack pnpm --filter @seishaber/api exec tsx src/collect-ars.ts` for an immediate collection. X is disabled even if credentials exist. Apply the new migration before starting. Existing accounts retain email login. New members sign in with their username and must change the initial password. Only user management appears under administration.

Gemini remains disabled pending eligibility and provider requirements. No eligible local summarizer has been established; unavailable summarization is shown explicitly. Test summaries must never be displayed as production output.

The owner-provided official SEIS logo is missing. Place it at `apps/web/public/brand/seis-logo.svg`; preserve its proportions and original file. The obsolete Python backend, RSS collectors, legacy dashboard and Alembic migrations have been removed from the active tree. They remain available in Git history before the V2 rewrite. Existing MySQL records and backups remain intact.

Production requires HTTPS, secure cookies, approved integration access and review of the verification findings before deployment. Set `TRUST_PROXY=true` only when the API is reachable exclusively through a trusted reverse proxy that sets `X-Forwarded-Proto` correctly. The included nginx listens on local HTTP; configure HTTPS termination before production. Never expose the API directly with proxy trust enabled. No software license is assigned by this change.
