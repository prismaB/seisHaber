# seisHaber frontend

The public news site and local editorial workspace consume the existing FastAPI API.

## Development

From the repository root, set `DATABASE_URL` and the server-only `SEISHABER_EDITOR_TOKEN`, then start the API with `python -m api.server`. In another terminal:

```sh
cd dashboard
npm ci
npm run dev
```

Vite serves the public feed at `http://127.0.0.1:5173/` and the local
editorial workspace at `http://127.0.0.1:5173/admin`. It proxies `/api`
to `http://127.0.0.1:8000` by default. Set `API_PROXY_TARGET` before
starting Vite to use a different local backend. Enter the editor token at
`/admin`. The browser keeps it in memory until sign-out or page reload.
See the root README for token generation and rotation.

The production frontend contains the public routes. Configure the static
host to fall back to `index.html` for `/haber/:id`. When configuring the
public API gateway, allow the required read routes for articles, article
detail and sources. Keep the authenticated management routes on loopback for local editing. Use `VITE_API_BASE_URL` at build time if the public read
gateway uses a separate origin.

See [DESIGN.md](DESIGN.md) for the visual system and brand asset location.

## Checks

```sh
npm run typecheck
npm run lint
npm run build
```
