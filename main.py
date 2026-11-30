from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config.settings import APP_NAME, VERSION, BASE_DIR
from backend.api.system import router as system_router
from backend.api.management import router as management_router
from backend.api.access import router as access_router
from backend.api.terminal import router as terminal_router

FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(
    title=APP_NAME,
    version=VERSION,
    description="LEXSUS SERVER 2.0 Management API"
)

app.mount(
    "/static",
    StaticFiles(directory=str(FRONTEND_DIR)),
    name="static"
)

app.include_router(system_router)
app.include_router(management_router)
app.include_router(access_router)
app.include_router(terminal_router)


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health", tags=["General"])
def health():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
