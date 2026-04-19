from pathlib import Path
import os

DATA_DIR = Path("data")
DB_PATH = DATA_DIR / "ad_agent.db"
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8080"))
