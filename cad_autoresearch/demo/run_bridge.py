"""Background bridge from the demo UI to the real M2 geometry-only runner."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Callable

from ..aero.xfoil_adapter import XfoilEvaluator  # noqa: F401  (documented alternative)
from ..cad.generator import generate_design
from ..config import load_config, parse_config
from ..engine.design_space import baseline_point, build_config, load_design_space, mutate
from ..engine.evaluator import GeometryEvaluator
from ..engine.store import experiment_id, make_record, register_record
from ..evaluation.report import geometry_hash, write_json_atomic

CONFIGS = Path(__file__).resolve().parents[1] / "configs"


def _default_runner(bridge: "RunBridge") -> None:
    """Run one real geometry-only candidate and record it in the M2 store."""

    space = load_design_space(CONFIGS / "design_space_b0.json")
    fan_config = load_config(CONFIGS / "baseline_b0.json")
    point = mutate(baseline_point(space), "airfoil.max_camber",
                   space.parameters[0].min)
    configuration = build_config(space, point)
    candidate = experiment_id("C1", 2)
    record_dir = bridge.root / "experiments" / "C1" / candidate
    record_dir.mkdir(parents=True, exist_ok=True)
    config_path = record_dir / "config.json"
    write_json_atomic(config_path, configuration)
    bridge.set_state("cad")
    output_dir = bridge.root / "exports" / candidate
    generate_design(
        config_path=config_path,
        output_dir=output_dir,
        experiments_dir=bridge.root / "experiments",
        experiment_name=candidate,
        write_experiment_record=False,
    )
    bridge.set_state("evaluating")
    evaluator = GeometryEvaluator()
    result = evaluator.evaluate(fan_config, output_dir)
    digest = geometry_hash(parse_config(configuration))
    register_record(
        bridge.root,
        make_record(
            candidate, "C1",
            parent_experiment="B0", strategy="ofat",
            hypothesis="Demo: low camber bound",
            parameter_changes={"airfoil.max_camber": {
                "from": baseline_point(space)["airfoil.max_camber"],
                "to": space.parameters[0].min,
            }},
            authoritative_parameters=point,
            configuration=configuration,
            geometry_hash=digest,
            evaluator=result.provenance,
            validation_status="passed" if result.status == "pass" else "failed",
            decision="valid" if result.status == "pass" else "invalid",
            status="completed",
            failure_reason=result.failure_reason,
            metrics=result.measurements,
            checks=list(result.checks),
            limitations=list(result.limitations),
            artifacts={"config_json": str(config_path),
                       "stl": str(output_dir / f"{candidate}.stl"),
                       "preview_png": str(output_dir / "preview.png"),
                       "validation_json": str(output_dir / "validation.json")},
        ),
    )
    write_json_atomic(
        bridge.root / "final" / "demo_current.json",
        {"experiment_id": candidate},
    )
    bridge.set_state("recorded")


class RunBridge:
    def __init__(
        self,
        root: str | Path,
        *,
        runner: Callable[["RunBridge"], None] | None = None,
        experiment: str = "C1-002",
    ):
        self.root = Path(root)
        self.runner = runner or _default_runner
        self.experiment = experiment
        self._state = "idle"
        self._error: str | None = None
        self._history: list[str] = ["idle"]
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def set_state(self, state: str) -> None:
        with self._lock:
            self._state = state
            self._history.append(state)

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "state": self._state,
                "experiment_id": self.experiment,
                "error": self._error,
                "history": list(self._history),
                "running": self.running,
            }

    def start(self) -> None:
        if self.running:
            return
        self._error = None
        self.set_state("proposing")
        self._thread = threading.Thread(target=self._run, name="demo-run", daemon=True)
        self._thread.start()

    def wait(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def _run(self) -> None:
        try:
            self.runner(self)
        except Exception as exc:
            self._error = str(exc)
            self.set_state("failed")
