# ytmusicauto extractor backend

Minimal `yt-dlp` resolver API for Cloudflare Worker fallback.

## Endpoints

- `GET /` -> health
- `GET /resolve/{videoId}` -> `{ "url": "...", "source": "yt-dlp" }`

Optional auth:

- Set `RESOLVER_TOKEN` env var
- Send `X-Resolver-Token: <token>` header

## Run locally (Docker)

```bash
docker build -t ytmusicauto-extractor .
docker run --rm -p 8080:8080 -e RESOLVER_TOKEN=change-me ytmusicauto-extractor
```

Test:

```bash
curl -H "X-Resolver-Token: change-me" http://localhost:8080/resolve/w03R44cfXjU
```

## Deploy hints (free-friendly)

- Render / Railway / Koyeb / Fly.io (Docker service)
- Set env vars:
  - `RESOLVER_TOKEN` (recommended)
  - `YTDLP_TIMEOUT_SECONDS` (optional, default `30`)

Then set Worker vars/secrets:

```bash
npx wrangler secret put EXTRACTOR_BACKEND_TOKEN
npx wrangler deploy --var EXTRACTOR_BACKEND_URL=https://your-service.example.com
```
