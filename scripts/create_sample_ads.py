import json
from datetime import datetime, timedelta, timezone
from urllib import request


BASE_URL = "http://127.0.0.1:8080"


def post_json(url: str, payload: dict) -> dict:
    req = request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    now = datetime.now(timezone.utc)
    start = (now - timedelta(minutes=5)).isoformat()
    end = (now + timedelta(days=1)).isoformat()

    ads = [
        {
            "name": "Morning Coffee Promo",
            "media_url": "https://cdn.local/coffee.mp4",
            "duration_sec": 15,
            "start_at": start,
            "end_at": end,
            "target_tags": ["entrance", "beverage"],
        },
        {
            "name": "Checkout Impulse Offer",
            "media_url": "https://cdn.local/checkout.jpg",
            "duration_sec": 10,
            "start_at": start,
            "end_at": end,
            "target_tags": ["checkout"],
        },
        {
            "name": "Store-Wide Brand Ad",
            "media_url": "https://cdn.local/brand.png",
            "duration_sec": 8,
            "start_at": start,
            "end_at": end,
            "target_tags": [],
        },
    ]

    for ad in ads:
        print(post_json(f"{BASE_URL}/ads", ad))


if __name__ == "__main__":
    main()
