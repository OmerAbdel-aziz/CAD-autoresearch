"""FastAPI bridge over the headless M2 runner and store.

This is a local prototype: no database, authentication, or deployment.  The M7
production dashboard can build on the same endpoints.
"""

from __future__ import annotations

from pathlib import Path
import threading
from typing import Any

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from ..engine.campaign import run_campaign
from ..engine.store import load_index, query, read_record

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DESIGN_SPACE = PACKAGE_ROOT / "configs" / "design_space_b0.json"


def _is_under(path: Path, base: Path) -> bool:
    try:
        path.relative_to(base)
        return True
    except ValueError:
        return False


def create_app(
    experiments_dir: str | Path | None = None,
    exports_dir: str | Path | None = None,
) -> FastAPI:
    """Build the prototype API app bound to explicit store/artifact directories."""

    root = Path(experiments_dir) if experiments_dir else PACKAGE_ROOT / "experiments"
    exports = Path(exports_dir) if exports_dir else PACKAGE_ROOT / "exports"
    app = FastAPI(title="cad_autoresearch dashboard prototype")
    static_dir = Path(__file__).parent / "static"
    if static_dir.is_dir():
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/api/campaigns")
    def list_campaigns() -> list[dict[str, Any]]:
        index = load_index(root)
        return [
            {"campaign_id": campaign_id, **details}
            for campaign_id, details in index["campaigns"].items()
        ]

    @app.get("/api/experiments")
    def list_experiments(
        campaign: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        return query(root, campaign_id=campaign, status=status)

    @app.get("/api/experiments/{campaign_id}/{experiment_id}")
    def get_experiment(campaign_id: str, experiment_id: str) -> dict[str, Any]:
        try:
            return read_record(root, campaign_id, experiment_id)
        except (FileNotFoundError, OSError) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/artifacts/{campaign_id}/{experiment_id}")
    def get_artifacts(campaign_id: str, experiment_id: str) -> dict[str, Any]:
        record = get_experiment(campaign_id, experiment_id)
        return {
            "experiment_id": experiment_id,
            "artifacts": record.get("artifacts", {}),
        }

    @app.get("/api/files/{campaign_id}/{experiment_id}/{artifact}")
    def get_file(campaign_id: str, experiment_id: str, artifact: str):
        allowed = {
            "config_json", "fcstd", "step", "stl", "rotor_step",
            "housing_step", "validation_json", "preview_png",
        }
        if artifact not in allowed:
            raise HTTPException(status_code=404, detail="unknown artifact")
        record = get_experiment(campaign_id, experiment_id)
        value = record.get("artifacts", {}).get(artifact)
        if not value:
            raise HTTPException(status_code=404, detail="artifact not recorded")
        path = Path(value)
        if not path.is_absolute():
            candidates = (exports / value, root / value)
            path = next(
                (candidate for candidate in candidates if candidate.is_file()),
                candidates[0],
            )
        if not path.is_file():
            raise HTTPException(status_code=404, detail="artifact file missing")
        resolved = path.resolve()
        bases = (exports.resolve(), root.resolve())
        if not any(_is_under(resolved, base) for base in bases):
            raise HTTPException(status_code=404, detail="artifact outside store")
        if artifact == "preview_png":
            return FileResponse(path, media_type="image/png")
        return FileResponse(path, filename=path.name, media_type="application/octet-stream")

    @app.post("/api/campaigns/{campaign_id}/run")
    def run(
        campaign_id: str,
        payload: dict[str, Any] | None = Body(default=None),
    ) -> dict[str, str]:
        options = payload or {}
        allowed = {"geometry-only", "xfoil-2d", "openfoam-cfd"}
        evaluator_name = options.get("evaluator")
        if evaluator_name is None:
            evaluator_name = (
                load_index(root)
                .get("campaigns", {})
                .get(campaign_id, {})
                .get("evaluator", "geometry-only")
            )
        if evaluator_name not in allowed:
            raise HTTPException(status_code=400, detail="unknown evaluator")

        def task() -> None:
            try:
                run_campaign(
                    DEFAULT_DESIGN_SPACE,
                    campaign_id,
                    experiments_dir=root,
                    exports_dir=exports,
                    max_experiments=options.get("max_experiments"),
                    force=bool(options.get("force", False)),
                    evaluator_name=evaluator_name,
                )
            except Exception as exc:  # pragma: no cover - background failure path
                print(f"dashboard campaign failed: {exc}")

        threading.Thread(target=task, name=f"campaign-{campaign_id}", daemon=True).start()
        return {"campaign_id": campaign_id, "status": "started"}

    @app.get("/")
    def index() -> Any:
        static = Path(__file__).parent / "static" / "index.html"
        if static.is_file():
            return FileResponse(static)
        return {"message": "dashboard prototype API is running"}

    return app
