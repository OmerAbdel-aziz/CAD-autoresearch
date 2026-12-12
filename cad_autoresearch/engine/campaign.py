"""OFAT campaign enumeration and deterministic dry-run reporting."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..aero.xfoil_adapter import XfoilEvaluator
from ..cfd.openfoam_adapter import OpenFoamEvaluator
from ..cad.generator import generate_design
from ..config import ConfigError, parse_config
from ..evaluation.report import geometry_hash, utc_now_iso, write_json_atomic
from .design_space import (
    DesignSpace,
    baseline_point,
    build_config,
    load_design_space,
    mutate,
)
from .evaluator import EvaluationError, GeometryEvaluator
from .store import (
    archive_campaign,
    experiment_id,
    load_index,
    make_record,
    query,
    register_campaign,
    register_record,
    resume,
)

PACKAGE_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Candidate:
    experiment_id: str
    campaign_id: str
    authoritative_parameters: dict[str, float]
    parameter_changes: dict[str, dict[str, float]]
    hypothesis: str


def enumerate_ofat(space: DesignSpace, campaign_id: str = "C1") -> tuple[Candidate, ...]:
    """Enumerate B0 plus one low/high variant of each parameter, deterministically."""

    baseline = baseline_point(space)
    candidates = [
        Candidate("B0", campaign_id, dict(baseline), {}, "Baseline B0")
    ]
    ordinal = 1
    for parameter in sorted(space.parameters, key=lambda item: item.id):
        for level, value in (("low", parameter.min), ("high", parameter.max)):
            point = mutate(baseline, parameter.id, value)
            candidates.append(
                Candidate(
                    experiment_id(campaign_id, ordinal),
                    campaign_id,
                    point,
                    {parameter.id: {"from": baseline[parameter.id], "to": value}},
                    f"OFAT: {parameter.id} from {baseline[parameter.id]} "
                    f"to {value} ({level} bound)",
                )
            )
            ordinal += 1
    return tuple(candidates)


def dry_run_report(
    design_space_path: str | Path, campaign_id: str = "C1"
) -> dict[str, Any]:
    """Build every planned configuration and report validity/hash without FreeCAD."""

    space = load_design_space(design_space_path)
    entries: list[dict[str, Any]] = []
    for candidate in enumerate_ofat(space, campaign_id):
        configuration = build_config(space, candidate.authoritative_parameters)
        try:
            config = parse_config(configuration)
        except ConfigError as exc:
            valid, error, digest = False, str(exc), None
        else:
            valid, error, digest = True, None, geometry_hash(config)
        entries.append(
            {
                "experiment_id": candidate.experiment_id,
                "hypothesis": candidate.hypothesis,
                "parameter_changes": candidate.parameter_changes,
                "configuration": configuration,
                "config_valid": valid,
                "config_error": error,
                "geometry_hash": digest,
            }
        )
    return {
        "campaign_id": campaign_id,
        "total": len(entries),
        "entries": tuple(entries),
    }


def _archive_directory(path: Path) -> Path | None:
    if not path.is_dir():
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    candidate = path.with_name(f"{path.name}.backup.{stamp}")
    suffix = 1
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.backup.{stamp}-{suffix}")
        suffix += 1
    path.rename(candidate)
    return candidate


def run_campaign(
    design_space_path: str | Path,
    campaign_id: str = "C1",
    *,
    experiments_dir: str | Path | None = None,
    exports_dir: str | Path | None = None,
    max_experiments: int | None = None,
    force: bool = False,
    render: bool = True,
    evaluator: Any | None = None,
    evaluator_name: str = "geometry-only",
) -> dict[str, Any]:
    """Execute pending OFAT candidates and write records plus a campaign report.

    The baseline B0 is treated as the parent and is not re-executed.  Every
    variant is recorded, including config-invalid and failed candidates.
    """

    space = load_design_space(design_space_path)
    root = Path(experiments_dir) if experiments_dir else PACKAGE_ROOT / "experiments"
    export_root = Path(exports_dir) if exports_dir else PACKAGE_ROOT / "exports"
    if evaluator is None:
        if evaluator_name == "geometry-only":
            evaluator = GeometryEvaluator()
        elif evaluator_name == "xfoil-2d":
            evaluator = XfoilEvaluator()
        elif evaluator_name == "openfoam-cfd":
            evaluator = OpenFoamEvaluator()
        else:
            raise ValueError(f"unknown evaluator: {evaluator_name}")

    all_candidates = enumerate_ofat(space, campaign_id)
    variants = [candidate for candidate in all_candidates if candidate.experiment_id != "B0"]
    planned_ids = [candidate.experiment_id for candidate in variants]
    run_ids = (
        planned_ids[:max_experiments]
        if max_experiments is not None
        else list(planned_ids)
    )
    if force:
        campaign_dir = root / campaign_id
        if campaign_dir.is_dir():
            archive_campaign(root, campaign_id)
            index = load_index(root)
            index["experiments"] = {
                key: value
                for key, value in index["experiments"].items()
                if value.get("campaign_id") != campaign_id
            }
            write_json_atomic(root / "index.json", index)
        for experiment in run_ids:
            _archive_directory(export_root / experiment)

    register_campaign(root, campaign_id, planned_ids, "ofat", evaluator=evaluator_name)
    pending_ids = set(resume(root, campaign_id)) & set(run_ids)

    for candidate in variants:
        if candidate.experiment_id not in pending_ids:
            continue
        experiment = candidate.experiment_id
        record_dir = root / campaign_id / experiment
        record_dir.mkdir(parents=True, exist_ok=True)
        configuration = build_config(space, candidate.authoritative_parameters)
        config_path = record_dir / "config.json"
        write_json_atomic(config_path, configuration)

        common = {
            "parent_experiment": "B0",
            "strategy": "ofat",
            "hypothesis": candidate.hypothesis,
            "parameter_changes": candidate.parameter_changes,
            "authoritative_parameters": candidate.authoritative_parameters,
            "configuration": configuration,
        }

        try:
            config = parse_config(configuration)
        except ConfigError as exc:
            register_record(
                root,
                make_record(
                    experiment,
                    campaign_id,
                    **common,
                    geometry_hash=None,
                    evaluator={"name": evaluator.name, "version": evaluator.version,
                               "protocol_version": evaluator.protocol_version},
                    validation_status="failed",
                    decision="invalid",
                    status="failed",
                    failure_reason=[f"config_invalid: {exc}"],
                    artifacts={"config_json": str(config_path)},
                ),
            )
            continue

        digest = geometry_hash(config)
        output_dir = export_root / experiment
        try:
            generate_design(
                config_path=config_path,
                output_dir=output_dir,
                experiments_dir=root,
                experiment_name=experiment,
                write_experiment_record=False,
                render=render,
            )
        except Exception as exc:  # geometry generation failure is data, not a crash
            register_record(
                root,
                make_record(
                    experiment,
                    campaign_id,
                    **common,
                    geometry_hash=digest,
                    evaluator={"name": evaluator.name, "version": evaluator.version,
                               "protocol_version": evaluator.protocol_version},
                    validation_status="failed",
                    decision="invalid",
                    status="failed",
                    failure_reason=[f"cad_failed: {exc}"],
                    artifacts={"config_json": str(config_path)},
                ),
            )
            continue

        artifacts = {"config_json": str(config_path)}
        artifacts.update(
            {
                "fcstd": str(output_dir / f"{experiment}.FCStd"),
                "step": str(output_dir / f"{experiment}.step"),
                "stl": str(output_dir / f"{experiment}.stl"),
                "rotor_step": str(output_dir / "rotor.step"),
                "housing_step": str(output_dir / "housing.step"),
                "validation_json": str(output_dir / "validation.json"),
                "preview_png": str(output_dir / "preview.png"),
            }
        )

        try:
            result = evaluator.evaluate(config, output_dir)
        except EvaluationError as exc:
            register_record(
                root,
                make_record(
                    experiment,
                    campaign_id,
                    **common,
                    geometry_hash=digest,
                    evaluator={"name": evaluator.name, "version": evaluator.version,
                               "protocol_version": evaluator.protocol_version},
                    validation_status="failed",
                    decision="invalid",
                    status="failed",
                    failure_reason=[f"evaluation_failed: {exc}"],
                    artifacts=artifacts,
                ),
            )
            continue

        passed = result.status == "pass"
        register_record(
            root,
            make_record(
                experiment,
                campaign_id,
                **common,
                geometry_hash=digest,
                evaluator=result.provenance,
                validation_status="passed" if passed else "failed",
                decision="valid" if passed else "invalid",
                status="completed",
                failure_reason=result.failure_reason,
                metrics=result.measurements,
                checks=list(result.checks),
                limitations=list(result.limitations),
                artifacts=artifacts,
            ),
        )

    records = query(root, campaign_id=campaign_id)
    baseline_config = build_config(space, baseline_point(space))
    baseline_hash = geometry_hash(parse_config(baseline_config))
    summary = {
        "valid": 0,
        "invalid": 0,
        "config_invalid": 0,
        "cad_failed": 0,
        "validation_failed": 0,
    }
    for record in records:
        if record["decision"] == "valid":
            summary["valid"] += 1
        else:
            summary["invalid"] += 1
        reasons = " ".join(record.get("failure_reason") or [])
        if "config_invalid" in reasons:
            summary["config_invalid"] += 1
        if "cad_failed" in reasons:
            summary["cad_failed"] += 1
        if "evaluation_failed" not in reasons and "validation" in reasons:
            summary["validation_failed"] += 1

    entries = [{
        "experiment_id": "B0",
        "decision": "baseline",
        "status": "completed",
        "geometry_hash": baseline_hash,
        "parameter_changes": {},
    }]
    for record in records:
        entries.append({
            "experiment_id": record["experiment_id"],
            "decision": record["decision"],
            "status": record["status"],
            "geometry_hash": record["geometry_hash"],
            "parameter_changes": record["parameter_changes"],
            "failure_reason": record["failure_reason"],
        })
    recorded_ids = {record["experiment_id"] for record in records}
    for experiment in planned_ids:
        if experiment not in recorded_ids:
            entries.append({
                "experiment_id": experiment,
                "decision": None,
                "status": "pending",
                "geometry_hash": None,
                "parameter_changes": {},
                "failure_reason": None,
            })

    report = {
        "campaign_id": campaign_id,
        "generated_at": utc_now_iso(),
        "strategy": "ofat",
        "evaluator": evaluator_name,
        "evaluation_protocol_version": evaluator.protocol_version,
        "total": len(planned_ids) + 1,
        "baseline": {"experiment_id": "B0", "geometry_hash": baseline_hash},
        "summary": summary,
        "entries": entries,
        "limitations": [
            "Geometry-only evaluation: no aerodynamic or acoustic ranking was performed.",
            "OFAT samples one parameter at a time and cannot detect parameter interactions.",
            "No candidate was promoted; final acceptance remains under human control.",
        ],
    }
    write_json_atomic(root / campaign_id / "report.json", report)
    return report
