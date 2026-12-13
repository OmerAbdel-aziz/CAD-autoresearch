"""FastAPI facade for the demo frontend."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .state import DemoConfig, build_demo_state


def create_app(
    root: str | Path,
    config: DemoConfig,
    bridge: Any,
) -> FastAPI:
    base = Path(root)
    static_dir = Path(__file__).parent / "static"
    app = FastAPI(title="CAD-autoresearch demo")
    if static_dir.is_dir():
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/api/demo/state")
    def state() -> dict[str, Any]:
        return build_demo_state(base, config)

    @app.get("/api/demo/status")
    def status() -> dict[str, Any]:
        return bridge.status()

    @app.post("/api/demo/run")
    def run() -> dict[str, str]:
        bridge.start()
        return {"status": "started"}

    @app.get("/api/demo/files/{experiment}/{name}")
    def file(experiment: str, name: str):
        path = base / "exports" / experiment / name
        resolved = path.resolve()
        if not resolved.is_relative_to((base / "exports").resolve()) or not resolved.is_file():
            raise HTTPException(status_code=404, detail="artifact not found")
        return FileResponse(resolved, filename=resolved.name)

    @app.get("/")
    def landing():
        page = static_dir / "index.html"
        if page.is_file():
            return FileResponse(page)
        return {"message": "CAD-autoresearch demo landing"}

    @app.get("/dashboard")
    def dashboard():
        page = static_dir / "dashboard.html"
        if page.is_file():
            return FileResponse(page)
        return {"message": "CAD-autoresearch demo dashboard"}

    return app
