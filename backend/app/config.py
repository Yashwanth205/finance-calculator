from pathlib import Path
import os
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env", override=False)

DATA_DIR = Path(os.getenv("RI_DATA_DIR", BASE_DIR / "data"))
SYNTHETIC_DATA_DIR = DATA_DIR / "synthetic"
UPLOAD_DATA_DIR = DATA_DIR / "uploads"
DB_PATH = Path(os.getenv("RI_DB_PATH", BASE_DIR / "backend" / "revenue_intelligence.db"))

SYNTHETIC_DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

ALLOWED_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
]

# AI Assistant Provider Settings (Backend-only; never expose API keys to frontend)
AI_PROVIDER = os.getenv("RI_AI_PROVIDER", "gemini").strip().lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen").strip() or "gemini-4-hydrogen"
CHAT_RATE_LIMIT_PER_MINUTE = int(os.getenv("RI_CHAT_RATE_LIMIT_PER_MIN", "20"))
CHAT_MAX_HISTORY_TURNS = int(os.getenv("RI_CHAT_MAX_HISTORY_TURNS", "10"))
