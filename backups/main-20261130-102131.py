from datetime import datetime, timezone
from fastapi import FastAPI
from config.settings import APP_NAME, VERSION
from backend.api.system import router as system_router

app = FastAPI(
    title=APP_NAME,
    version=VERSION,
    description="LEXSUS SERVER 2.0 Management API"
)

app.include_router(system_router)


@app.get("/", tags=["General"])
def root():
    return {
        "name": APP_NAME,
        "version": VERSION,
        "status": "online"
    }


@app.get("/health", tags=["General"])
def health():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
