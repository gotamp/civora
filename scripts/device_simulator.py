import argparse
import json
import time
from datetime import datetime, timezone
from urllib import request


def post_json(url: str, payload: dict) -> dict:
    req = request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_json(url: str) -> dict:
    with request.urlopen(url) as resp:
        return json.loads(resp.read().decode("utf-8"))


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulate an in-store ad display device")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--device-id", required=True)
    parser.add_argument("--name", default="Front TV")
    parser.add_argument("--location", default="Entrance")
    parser.add_argument("--tags", default="entrance,beverage")
    parser.add_argument("--poll-seconds", type=int, default=5)
    args = parser.parse_args()

    tags = [t.strip() for t in args.tags.split(",") if t.strip()]

    register_payload = {
        "device_id": args.device_id,
        "name": args.name,
        "location": args.location,
        "tags": tags,
    }
    print("register:", post_json(f"{args.base_url}/devices/register", register_payload))

    while True:
        post_json(f"{args.base_url}/devices/heartbeat", {"device_id": args.device_id})
        result = get_json(f"{args.base_url}/devices/{args.device_id}/next")
        ad = result.get("ad")
        if ad:
            print(f"displaying ad {ad['id']} ({ad['name']}) -> {ad['media_url']}")
            post_json(
                f"{args.base_url}/events/impression",
                {
                    "ad_id": ad["id"],
                    "device_id": args.device_id,
                    "displayed_at": utc_now_iso(),
                },
            )
        else:
            print("no ad available")

        time.sleep(args.poll_seconds)


if __name__ == "__main__":
    main()
