# seisHaber editorial dashboard

The dashboard consumes the existing FastAPI management API. It does not connect to MySQL.

## Development

From the repository root, start the API with `python api/server.py`. In another terminal:

```sh
cd dashboard
npm ci
npm run dev
```

Vite serves the interface at `http://127.0.0.1:5173`. It proxies `/api` to `http://127.0.0.1:8000` by default. Set `API_PROXY_TARGET` before starting Vite to use a different backend. For deployments, set `VITE_API_BASE_URL` at build time to the API origin or path. The API permits the configured `FRONTEND_ORIGIN`.

## Checks

```sh
npm run typecheck
npm run lint
npm run build
```
