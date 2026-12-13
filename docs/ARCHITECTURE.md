# V2 architecture

This supersedes the previous Python/FastAPI architecture. seisHaber is a private editorial modular monolith with two TypeScript applications: NestJS REST API and React/Vite UI. MySQL is authoritative and Prisma owns V2 migrations. Legacy RSS records remain separate from the X news workflow; see MIGRATION.md.

The API owns authentication, server sessions, authorization, source validation, collection, editorial records, summaries, activity and configuration. React consumes REST and never receives provider secrets. Manual and scheduled collection share a service. Source identity and post IDs prevent duplicates. UTC is stored; Turkish UI displays Europe/Istanbul time.

Only official authorized X API access is permitted. Summarization availability must be truthful. Gemini remains disabled pending eligibility. No public news pages, publishing, ranking or image generation.
