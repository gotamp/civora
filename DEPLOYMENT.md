# Deploy Civora

Civora can run on any server or hosting platform that supports Python or Docker.

## Docker

Build and run locally:

```bash
docker build -t civora .
docker run --rm -p 8080:8080 civora
```

Open:

```text
http://localhost:8080/store
```

## VPS

On a remote Linux server:

```bash
git clone https://github.com/gotamp/civora.git
cd civora
HOST=0.0.0.0 PORT=8080 python3 scripts/run_server.py
```

Then put Nginx, Caddy, or another reverse proxy in front of port `8080` for HTTPS and a public domain.

## Notes

- Runtime quote exports are written to `data/quote_requests/`.
- Local SQLite runtime files are ignored by git.
- The app does not require external Python packages for normal storefront serving.
