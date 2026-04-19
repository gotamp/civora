import sys
from pathlib import Path

# Allow running from scripts/ without installing package.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from local_ad_agent.server import run


if __name__ == "__main__":
    run()
