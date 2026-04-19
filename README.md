# Local In-Store Ad Agent

A local service to manage and deliver ads to physical in-store devices (TVs, kiosks, digital signage).

## What this MVP does

- Register in-store devices with location and tags
- Create ad campaigns with active windows and target tags
- Serve the next eligible ad per device (round-robin)
- Track ad impressions from devices
- Expose summary metrics

## Architecture

- `local_ad_agent/server.py`: HTTP API server
- `local_ad_agent/storage.py`: SQLite persistence and selection logic
- `scripts/device_simulator.py`: Simulated physical display device
- `scripts/create_sample_ads.py`: Seed sample campaigns

## Run locally

1. Start server:

```bash
python3 scripts/run_server.py
```

2. Seed sample ads in another terminal:

```bash
python3 scripts/create_sample_ads.py
```

3. Simulate a device:

```bash
python3 scripts/device_simulator.py --device-id screen-1 --tags entrance,beverage
```

4. Check metrics:

```bash
curl http://127.0.0.1:8080/metrics/summary
```

5. Open dashboard:

```bash
open http://127.0.0.1:8080/dashboard
```

6. Open Creative Studio:

```bash
open http://127.0.0.1:8080/creative-studio
```

## API endpoints

- `GET /health`
- `POST /devices/register`
- `POST /devices/heartbeat`
- `GET /devices`
- `GET /devices/{device_id}/next`
- `POST /ads`
- `GET /ads`
- `POST /events/impression`
- `GET /metrics/summary`
- `GET /dashboard`
- `GET /creative-studio`
- `POST /creative/generate`

## AI creative generation

- Set `OPENAI_API_KEY` to enable live AI generation.
- Optional: set `OPENAI_MODEL` (default `gpt-4.1-mini`).
- Without key/network, the endpoint still returns a local fallback creative draft.
- In Creative Studio, use `Generate + Save Campaign Ad` for one-click draft-to-campaign creation.

## Ad payload example

```json
{
  "name": "Morning Coffee Promo",
  "media_url": "https://cdn.local/coffee.mp4",
  "duration_sec": 15,
  "start_at": "2026-02-07T15:00:00+00:00",
  "end_at": "2026-02-08T15:00:00+00:00",
  "target_tags": ["entrance", "beverage"]
}
```

## Run tests

```bash
python3 -m unittest discover -s tests -v
```
