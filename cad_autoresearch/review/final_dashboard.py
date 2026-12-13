"""Production dashboard for the final engineering review."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def create_final_app(root: str | Path) -> FastAPI:
    review_root = Path(root)
    final_dir = review_root / "final"
    app = FastAPI(title="CAD-autoresearch final review")
    static_dir = Path(__file__).parent / "static"
    if static_dir.is_dir():
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/api/report")
    def report() -> dict[str, Any]:
        path = final_dir / "report.json"
        if not path.is_file():
            raise HTTPException(status_code=404, detail="report not generated")
        return json.loads(path.read_text(encoding="utf-8"))

    @app.get("/api/approval")
    def approval() -> dict[str, Any]:
        path = final_dir / "approval.json"
        if not path.is_file():
            return {"decision": "pending"}
        return json.loads(path.read_text(encoding="utf-8"))

    @app.get("/api/files/{experiment}/{name}")
    def artifact(experiment: str, name: str):
        path = review_root / "exports" / experiment / name
        if not path.is_file():
            raise HTTPException(status_code=404, detail="artifact missing")
        return FileResponse(path, filename=path.name)

    @app.get("/")
    def index() -> Any:
        page = static_dir / "index.html"
        if page.is_file():
            return FileResponse(page)
        return {"message": "CAD-autoresearch final review dashboard"}

    return app
