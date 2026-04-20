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

## Render

Render can deploy directly from the repository using the included `render.yaml` Blueprint.

1. Push the repo to GitHub.
2. Open Render and choose **New > Blueprint**.
3. Select `gotamp/civora`.
4. Render will read `render.yaml`, build the Docker image, and deploy the web service.
5. After deploy, use the generated `https://<service-name>.onrender.com` URL.

Shortcut:

```text
https://dashboard.render.com/blueprint/new?repo=https://github.com/gotamp/civora
```

The service uses:

- Runtime: Docker
- Dockerfile: `./Dockerfile`
- Health check: `/health`
- Host binding: `0.0.0.0`
- Auto deploy on commits to `main`

## Notes

- Runtime quote exports are written to `data/quote_requests/`.
- On most app hosts, runtime files are ephemeral unless a persistent disk/database is configured.
- Local SQLite runtime files are ignored by git.
- The app does not require external Python packages for normal storefront serving.
