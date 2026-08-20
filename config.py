import os
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw_pages"
CHROMA_DB_DIR = DATA_DIR / "chroma_db"

RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
CHROMA_DB_DIR.mkdir(parents=True, exist_ok=True)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN")


def _origins_from_env() -> list[str]:
    """Returns explicitly allowed browser origins for the API."""
    raw_origins = os.getenv(
        "CORS_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000"
    )
    return [origin.strip().rstrip("/") for origin in raw_origins.split(",") if origin.strip()]


CORS_ORIGINS = _origins_from_env()
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-2")
GENERATION_MODEL = os.getenv("GENERATION_MODEL", "gemini-3.5-flash")

CHUNK_SIZE = 800  
CHUNK_OVERLAP = 150  
MAX_CRAWL_PAGES = 100

def validate_config():
    """Validates that key configurations are set properly."""
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        print("\n" + "="*80)
        print(" WARNING: GEMINI_API_KEY is not set in your .env file!")
        print(" Please copy .env.example to .env and set your GEMINI_API_KEY.")
        print(" Obtain a key from Google AI Studio: https://aistudio.google.com/")
        print("="*80 + "\n")
        return False
    return True
