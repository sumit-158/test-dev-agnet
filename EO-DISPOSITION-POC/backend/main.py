"""App factory: registers the routers and serves the built frontend."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.config import get_settings
from backend.routers import me

STATIC_DIR = Path(__file__).parent / "static"


def create_app() -> FastAPI:
    get_settings()  # A missing setting stops the start, not the first request.
    app = FastAPI(title="Risk Inventory Disposition Intelligence Platform")
    app.include_router(me.router)
    # Mounted last: "/" matches every path that no router has taken.
    if STATIC_DIR.is_dir():
        app.mount("/", StaticFiles(directory=STATIC_DIR, html=True))
    return app


app = create_app()
