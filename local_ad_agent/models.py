from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Device:
    id: int
    device_id: str
    name: str
    location: str
    tags_csv: str
    last_heartbeat_at: Optional[str]


@dataclass
class Ad:
    id: int
    name: str
    media_url: str
    duration_sec: int
    start_at: str
    end_at: str
    target_tags_csv: str
    created_at: str

    def is_active(self, now: datetime) -> bool:
        start = datetime.fromisoformat(self.start_at)
        end = datetime.fromisoformat(self.end_at)
        return start <= now <= end
