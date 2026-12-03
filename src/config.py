# src/config.py
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()                     # also works with Streamlit secrets

BASE_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = BASE_DIR / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")
if not REPLICATE_API_TOKEN:
    raise RuntimeError("❗ REPLICATE_API_TOKEN not set (use .streamlit/secrets.toml)")

# Rate‑limit: max 20 calls / day for free tier (adjust as needed)
DAILY_CALL_LIMIT = int(os.getenv("DAILY_CALL_LIMIT", "20"))
