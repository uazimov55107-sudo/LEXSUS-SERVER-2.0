from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

APP_NAME = "LEXSUS SERVER 2.0"
VERSION = "2.0.0"
HOST = "0.0.0.0"
PORT = 8878

DATABASE_URL = f"sqlite:///{BASE_DIR}/database/lexsus.db"

LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)
