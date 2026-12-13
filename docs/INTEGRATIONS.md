# Integration requirements

Official documentation reviewed on 2026-12-13:

- [NestJS 11 first steps](https://docs.nestjs.com/v11/first-steps): Node.js 20 or newer. This workspace targets Node.js 22.12+.
- [Prisma 7 requirements](https://www.prisma.io/docs/orm/v7/reference/system-requirements): Node.js 22.12+ and TypeScript 5.4+ supported.
- [Prisma MySQL adapter](https://www.prisma.io/docs/orm/v7/core-concepts/supported-databases/mysql): use the MySQL datasource and MariaDB driver adapter. Prisma Client is generated during build.
- [X user posts endpoint](https://docs.x.com/x-api/users/get-posts): official user timeline API with incremental and pagination parameters. Only the fixed official API host is allowed by the collector.
- [X pricing](https://docs.x.com/x-api/getting-started/pricing): access uses purchased credits and per-resource billing. Confirm current costs and spending limits in the owner-controlled Developer Console before collection; access is not assumed free.
- [X developer policy](https://docs.x.com/developer-terms/policy): the owner must confirm the intended storage, derived summaries, deletion processing and private display are permitted by their agreement. Never infer that a configured token grants unlimited reuse rights.

Live X requests require an authorized server-side bearer token and approved account access. Automated fixtures only verify the integration boundary. No default X accounts or production fixture news are installed. Live integration remains unverified until credentials and applicable content permissions are supplied.

Gemini is disabled. No eligibility bypass or arbitrary provider URL exists. Summarization availability must be reported honestly in the UI and API. An eligible and licensed local provider has not been established in this phase.

Dependency audit remediation upgraded NestJS within 11.x, Prisma within 7.x and React Router within 7.x. Security overrides constrain transitive dependencies to patched releases. `pnpm audit --prod` returned zero findings after this update; this does not establish application security or future advisory status.
