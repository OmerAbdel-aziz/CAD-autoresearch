"""Orchestrate B0 CAD generation, validation, and export.

FreeCAD is imported only inside :func:`generate_baseline` so the rest of the
package can be imported and tested without a CAD engine.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cad_autoresearch import __version__
from cad_autoresearch.cad.blade import build_blade_sections, min_designed_section_thickness_mm
from cad_autoresearch.cad.freecad_runtime import require_freecad
from cad_autoresearch.cad.housing import make_housing
from cad_autoresearch.cad.rotor import make_rotor
from cad_autoresearch.config import FanConfig, load_config
from cad_autoresearch.evaluation.geometry_validator import (
    export_checks,
    validate_geometry,
)
from cad_autoresearch.evaluation.preview import render_preview
from cad_autoresearch.evaluation.report import (
    make_experiment_record,
    write_json_atomic,
)


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = PACKAGE_ROOT / "configs" / "baseline_b0.json"


class OutputExistsError(RuntimeError):
    """Raised when a non-empty experiment output directory already exists."""


class GenerationError(RuntimeError):
    """Raised when CAD generation or export fails."""


@dataclass
class GenerationResult:
    output_dir: Path
    report: Any
    experiment: dict[str, Any] | None
    artifacts: dict[str, Path]

    @property
    def status(self) -> str:
        return self.report.status


def generate_baseline(
    config_path: str | Path = DEFAULT_CONFIG,
    output_dir: str | Path | None = None,
    experiments_dir: str | Path | None = None,
    *,
    archive_existing: bool = False,
    render: bool = True,
    hypothesis: str = "Initial baseline geometry",
) -> GenerationResult:
    """Generate, validate, and export the B0 baseline experiment."""

    return _generate(
        config_path=config_path,
        output_dir=output_dir,
        experiments_dir=experiments_dir,
        archive_existing=archive_existing,
        render=render,
        hypothesis=hypothesis,
        experiment_name=None,
        write_experiment_record=True,
        strategy="baseline",
        decision="baseline",
        parent_experiment=None,
        parameter_changes={},
    )


def generate_design(
    config_path: str | Path,
    output_dir: str | Path,
    experiments_dir: str | Path,
    *,
    experiment_name: str | None = None,
    archive_existing: bool = False,
    render: bool = True,
    hypothesis: str = "Geometry-only campaign candidate",
    write_experiment_record: bool = False,
) -> GenerationResult:
    """Generate, validate, and export one campaign candidate.

    The caller supplies explicit output directories.  The experiment record is
    written by the campaign store (not here) so it can use the M2 v2 schema.
    """

    return _generate(
        config_path=config_path,
        output_dir=output_dir,
        experiments_dir=experiments_dir,
        archive_existing=archive_existing,
        render=render,
        hypothesis=hypothesis,
        experiment_name=experiment_name,
        write_experiment_record=write_experiment_record,
        strategy="ofat",
        decision="valid",
        parent_experiment="B0",
        parameter_changes={},
    )


def _generate(
    *,
    config_path: str | Path,
    output_dir: str | Path | None,
    experiments_dir: str | Path | None,
    archive_existing: bool,
    render: bool,
    hypothesis: str,
    experiment_name: str | None,
    write_experiment_record: bool,
    strategy: str,
    decision: str,
    parent_experiment: str | None,
    parameter_changes: dict[str, Any],
) -> GenerationResult:
    require_freecad()
    config = load_config(config_path)
    name = experiment_name or config.name
    output_path = Path(output_dir) if output_dir else PACKAGE_ROOT / "exports" / name
    experiments_path = (
        Path(experiments_dir) if experiments_dir else PACKAGE_ROOT / "experiments"
    )
    experiment_path = experiments_path / name

    _prepare_directory(output_path, archive_existing)
    if write_experiment_record:
        _prepare_directory(experiment_path, archive_existing)

    import FreeCAD  # type: ignore
    import Import  # type: ignore
    import Mesh  # type: ignore
    import MeshPart  # type: ignore
    import Part  # type: ignore

    artifacts: dict[str, Path] = {
        "fcstd": output_path / f"{name}.FCStd",
        "step": output_path / f"{name}.step",
        "stl": output_path / f"{name}.stl",
        "rotor_step": output_path / "rotor.step",
        "housing_step": output_path / "housing.step",
        "validation_json": output_path / "validation.json",
        "preview_png": output_path / "preview.png",
    }

    document_name = f"{name}_CAD"
    doc = FreeCAD.newDocument(document_name)
    try:
        rotor_result = make_rotor(config)
        housing_shape = make_housing(config)

        rotor_obj = doc.addObject("Part::Feature", "Rotor")
        rotor_obj.Shape = rotor_result.shape
        housing_obj = doc.addObject("Part::Feature", "Housing")
        housing_obj.Shape = housing_shape
        doc.recompute()
        doc.saveAs(str(artifacts["fcstd"]))

        Import.export([rotor_obj], str(artifacts["rotor_step"]))
        Import.export([housing_obj], str(artifacts["housing_step"]))
        Import.export([rotor_obj, housing_obj], str(artifacts["step"]))

        assembly_shape = Part.makeCompound([rotor_result.shape, housing_shape])
        mesh = MeshPart.meshFromShape(
            Shape=assembly_shape,
            LinearDeflection=config.export.stl_linear_deflection_mm,
            AngularDeflection=config.export.stl_angular_deflection_rad,
            Relative=False,
        )
        mesh_obj = doc.addObject("Mesh::Feature", f"{name}_Mesh")
        mesh_obj.Mesh = mesh
        doc.recompute()
        try:
            Mesh.export([mesh_obj], str(artifacts["stl"]))
        except Exception:
            mesh.write(str(artifacts["stl"]))

        if render:
            render_preview(
                rotor_result.shape,
                housing_shape,
                artifacts["preview_png"],
                size_px=config.export.preview_size_px,
                tolerance_mm=max(0.05, config.export.stl_linear_deflection_mm),
            )

        sections = build_blade_sections(config, azimuth_deg=0.0)
        thicknesses = [section.profile.max_thickness_mm for section in sections]
        report = validate_geometry(
            config,
            rotor_result.shape,
            housing_shape,
            blade_count_constructed=rotor_result.blade_count,
            blade_section_thicknesses_mm=thicknesses,
            artifacts={key: str(path) for key, path in artifacts.items()},
        )
        report.experiment_id = name
        report.measurements["min_nominal_section_thickness_mm"] = (
            min_designed_section_thickness_mm(config)
        )

        geometry_artifacts = {
            key: str(path)
            for key, path in artifacts.items()
            if key not in {"validation_json", "experiment_json", "experiment_json_export"}
        }

        # Write a report first so validation.json itself can be checked, then
        # add the artifact checks and write the final report.
        report.write(artifacts["validation_json"])
        export_checks(report, geometry_artifacts)
        report.add(
            "export.validation_json.exists",
            "export",
            "pass" if artifacts["validation_json"].is_file() else "fail",
            expected="file exists",
            actual=str(artifacts["validation_json"]),
            message="validation report artifact",
        )
        report.write(artifacts["validation_json"])

        experiment: dict[str, Any] | None = None
        if write_experiment_record:
            experiment = make_experiment_record(
                config,
                report,
                hypothesis=hypothesis,
                parent_experiment=parent_experiment,
                parameter_changes=parameter_changes,
                strategy=strategy,
                decision=decision,
                artifacts={key: str(path) for key, path in artifacts.items()},
                created_at=report.generated_at,
            )
            experiment_json = experiment_path / "experiment.json"
            write_json_atomic(experiment_json, experiment)
            write_json_atomic(output_path / "experiment.json", experiment)
            artifacts["experiment_json"] = experiment_json
            artifacts["experiment_json_export"] = output_path / "experiment.json"
            report.add(
                "export.experiment_json.exists",
                "export",
                "pass" if experiment_json.is_file() else "fail",
                expected="file exists",
                actual=str(experiment_json),
                message="experiment record artifact",
            )
            report.write(artifacts["validation_json"])

        return GenerationResult(
            output_dir=output_path,
            report=report,
            experiment=experiment,
            artifacts=artifacts,
        )
    finally:
        try:
            FreeCAD.closeDocument(document_name)
        except Exception:
            pass


def _prepare_directory(path: Path, archive_existing: bool) -> None:
    if path.exists():
        if not path.is_dir():
            raise OutputExistsError(f"output path exists and is not a directory: {path}")
        contents = list(path.iterdir())
        if contents:
            if not archive_existing:
                raise OutputExistsError(
                    f"refusing to overwrite non-empty directory {path}; "
                    "use --force to archive it first"
                )
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            backup = path.with_name(f"{path.name}.backup.{stamp}")
            path.rename(backup)
    path.mkdir(parents=True, exist_ok=True)


def dry_run_summary(config: FanConfig) -> dict[str, Any]:
    """Return deterministic geometry statistics without FreeCAD."""

    from cad_autoresearch.cad.blade import (
        blade_envelope_radius_mm,
        build_blade_sections,
        root_tangential_gap_mm,
    )

    sections = build_blade_sections(config, azimuth_deg=0.0)
    thicknesses = [section.profile.max_thickness_mm for section in sections]
    return {
        "config": str(config.name),
        "airfoil": {
            "designation": config.airfoil.designation,
            "max_camber_mm_at_root": sections[1].profile.max_camber_mm,
            "max_thickness_mm_at_root": thicknesses[1],
            "points_per_surface": config.airfoil.points_per_surface,
        },
        "blade_count": config.rotor.blade_count,
        "stations": [
            {
                "fraction": station.fraction,
                "radius_mm": station.radius_mm,
                "chord_mm": station.chord_mm,
                "pitch_deg": station.pitch_deg,
            }
            for station in config.blade.stations
        ],
        "root_embed_mm": config.blade.root_embed_mm,
        "pitch_axis_fraction": config.blade.pitch_axis_fraction,
        "rotor_nominal_diameter_mm": config.rotor.diameter_mm,
        "rotor_envelope_radius_mm": blade_envelope_radius_mm(config),
        "duct_radius_mm": config.duct_radius_mm,
        "nominal_tip_clearance_mm": config.nominal_tip_clearance_mm,
        "envelope_clearance_mm": config.duct_radius_mm - blade_envelope_radius_mm(config),
        "min_measured_section_thickness_mm": min(thicknesses),
        "root_tangential_gap_mm": root_tangential_gap_mm(config),
        "freecad_required": True,
    }
