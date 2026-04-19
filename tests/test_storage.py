import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from local_ad_agent.storage import Storage


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test.db"
        self.storage = Storage(self.db_path)
        self.storage.register_device(
            {
                "device_id": "dev-1",
                "name": "Test Screen",
                "location": "Entrance",
                "tags": ["entrance", "beverage"],
            }
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _active_window(self):
        now = datetime.now(timezone.utc)
        return (now - timedelta(minutes=1)).isoformat(), (now + timedelta(minutes=30)).isoformat()

    def test_next_ad_matches_tags_or_global(self) -> None:
        start, end = self._active_window()
        self.storage.create_ad(
            {
                "name": "Beverage Ad",
                "media_url": "x",
                "duration_sec": 10,
                "start_at": start,
                "end_at": end,
                "target_tags": ["beverage"],
            }
        )
        self.storage.create_ad(
            {
                "name": "Checkout Ad",
                "media_url": "y",
                "duration_sec": 10,
                "start_at": start,
                "end_at": end,
                "target_tags": ["checkout"],
            }
        )
        self.storage.create_ad(
            {
                "name": "Global Ad",
                "media_url": "z",
                "duration_sec": 10,
                "start_at": start,
                "end_at": end,
                "target_tags": [],
            }
        )

        names = {
            self.storage.next_ad_for_device("dev-1")["name"],
            self.storage.next_ad_for_device("dev-1")["name"],
        }
        self.assertEqual(names, {"Beverage Ad", "Global Ad"})

    def test_rotation_round_robin(self) -> None:
        start, end = self._active_window()
        self.storage.create_ad(
            {
                "name": "Ad One",
                "media_url": "x",
                "duration_sec": 10,
                "start_at": start,
                "end_at": end,
                "target_tags": [],
            }
        )
        self.storage.create_ad(
            {
                "name": "Ad Two",
                "media_url": "y",
                "duration_sec": 10,
                "start_at": start,
                "end_at": end,
                "target_tags": [],
            }
        )

        first = self.storage.next_ad_for_device("dev-1")["name"]
        second = self.storage.next_ad_for_device("dev-1")["name"]
        third = self.storage.next_ad_for_device("dev-1")["name"]

        self.assertEqual(first, "Ad One")
        self.assertEqual(second, "Ad Two")
        self.assertEqual(third, "Ad One")


if __name__ == "__main__":
    unittest.main()
