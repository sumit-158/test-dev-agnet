"""App factory: registers the routers and serves the built frontend."""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, Response
from starlette.types import Scope

from backend.config import get_settings
from backend.routers import decisions, me, parts, progress, worklist

STATIC_DIR = Path(__file__).parent / "static"


class FrontendFiles(StaticFiles):
    """The built frontend. An address that is no file is a screen, so it gets index.html."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404 or not _is_screen_address(scope["path"]):
                raise
            return await super().get_response("index.html", scope)

    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        if Path(full_path).name != "index.html":
            return super().file_response(full_path, stat_result, scope, status_code)
        # index.html names the current bundles, so the browser asks for it every time. Always sent
        # in full: "not modified" compares file date and size, which a deployment can leave equal.
        return FileResponse(
            full_path,
            status_code=status_code,
            headers={"Cache-Control": "no-cache"},
            stat_result=stat_result,
        )


def _is_screen_address(address: str) -> bool:
    """False for the API, for a missing asset and for an address that climbs with `..`."""
    parts = [part for part in address.split("/") if part not in ("", ".")]
    return ".." not in parts and parts[:1] not in (["api"], ["assets"])


def create_app() -> FastAPI:
    get_settings()  # A missing setting stops the start, not the first request.
    app = FastAPI(title="Risk Inventory Disposition Intelligence Platform")
    app.include_router(me.router)
    app.include_router(worklist.router)
    app.include_router(progress.router)
    # Before parts: its part route takes every longer address too.
    app.include_router(decisions.router)
    app.include_router(parts.router)
    # Mounted last: "/" matches every path that no router has taken.
    if STATIC_DIR.is_dir():
        app.mount("/", FrontendFiles(directory=STATIC_DIR, html=True))
    return app


app = create_app()
