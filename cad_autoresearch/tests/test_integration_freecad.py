"""FreeCAD integration tests for the B0 generator.

These tests skip explicitly when FreeCAD is unavailable.  A skip is not a pass:
the final report must state that CAD execution was not verified.
"""

from __future__ import annotations

import json
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile

from cad_autoresearch.cad.freecad_runtime import get_freecad_info
from cad_autoresearch.config import load_config

BASELINE = Path(__file__).resolve().parents[1] / "configs" / "baseline_b0.json"


def freecad_available() -> bool:
    return get_freecad_info().module_available


@unittest.skipUnless(freecad_available(), "FreeCAD Python modules are unavailable")
class TestCampaignEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="fan_campaign_")
        cls.root = Path(cls.temp.name)
        from cad_autoresearch.engine.campaign import run_campaign

        repo_root = Path(__file__).resolve().parents[2]
        space = repo_root / "cad_autoresearch" / "configs" / "design_space_b0.json"
        cls.report = run_campaign(
            space,
            "C1",
            experiments_dir=cls.root / "experiments",
            exports_dir=cls.root / "exports",
            max_experiments=3,
        )

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_report_and_records(self):
        self.assertEqual(self.report["total"], 15)
        self.assertEqual(self.report["summary"]["valid"], 3)
        report_path = self.root / "experiments" / "C1" / "report.json"
        self.assertTrue(report_path.is_file())

    def test_cad_artifacts_exist_for_generated_candidates(self):
        for ordinal in (1, 2, 3):
            experiment = f"C1-{ordinal:03d}"
            export = self.root / "exports" / experiment
            self.assertTrue((export / f"{experiment}.FCStd").is_file())
            self.assertTrue((export / "validation.json").is_file())
            record = self.root / "experiments" / "C1" / experiment / "experiment.json"
            self.assertTrue(record.is_file())
            self.assertEqual(json.loads(record.read_text(encoding="utf-8"))["decision"], "valid")


@unittest.skipUnless(freecad_available(), "FreeCAD Python modules are unavailable")
class TestGenerateDesign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="fan_design_")
        cls.root = Path(cls.temp.name)
        from cad_autoresearch.cad.generator import generate_design

        cls.result = generate_design(
            BASELINE,
            output_dir=cls.root / "exports" / "C1-001",
            experiments_dir=cls.root / "experiments",
            experiment_name="C1-001",
            write_experiment_record=False,
        )

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_design_generation_passes_with_explicit_dirs(self):
        self.assertEqual(self.result.status, "pass", self.result.report.failure_reason)

    def test_artifacts_use_experiment_name(self):
        for name in ("fcstd", "step", "stl", "validation_json"):
            path = self.result.artifacts[name]
            self.assertEqual(path.parent.name, "C1-001")
            self.assertTrue(path.is_file())
        self.assertTrue((self.root / "exports" / "C1-001" / "C1-001.FCStd").is_file())

    def test_no_v1_experiment_record_is_written_for_designs(self):
        self.assertFalse((self.root / "experiments" / "C1-001" / "experiment.json").exists())


@unittest.skipUnless(freecad_available(), "FreeCAD Python modules are unavailable")
class TestB0EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_config(BASELINE)
        cls.temp = tempfile.TemporaryDirectory(prefix="fan_b0_")
        cls.root = Path(cls.temp.name)
        from cad_autoresearch.cad.generator import generate_baseline

        cls.result = generate_baseline(
            BASELINE,
            output_dir=cls.root / "exports" / "B0",
            experiments_dir=cls.root / "experiments",
        )

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_generation_passes(self):
        self.assertEqual(self.result.status, "pass", self.result.report.failure_reason)
        self.assertGreater(self.result.report.summary["pass"], 0)

    def test_required_artifacts_exist(self):
        for name in (
            "fcstd",
            "step",
            "stl",
            "rotor_step",
            "housing_step",
            "validation_json",
            "preview_png",
        ):
            path = self.result.artifacts[name]
            self.assertTrue(path.is_file(), f"{name} missing: {path}")
            self.assertGreater(path.stat().st_size, 0, f"{name} is empty")

    def test_step_headers(self):
        for name in ("step", "rotor_step", "housing_step"):
            header = self.result.artifacts[name].read_text(
                encoding="utf-8", errors="replace"
            )[:100]
            self.assertIn("ISO-10303-21", header)

    def test_stl_has_triangles(self):
        data = self.result.artifacts["stl"].read_bytes()
        self.assertGreaterEqual(len(data), 84)
        triangles = struct.unpack("<I", data[80:84])[0]
        self.assertGreater(triangles, 0)

    def test_fcstd_is_a_document_archive(self):
        with zipfile.ZipFile(self.result.artifacts["fcstd"]) as archive:
            self.assertIn("Document.xml", archive.namelist())

    def test_preview_is_png(self):
        header = self.result.artifacts["preview_png"].read_bytes()[:8]
        self.assertEqual(header, b"\x89PNG\r\n\x1a\n")

    def test_measured_clearance(self):
        measurements = self.result.report.measurements
        self.assertAlmostEqual(measurements["nominal_tip_clearance_mm"], 1.0, places=3)
        self.assertGreater(measurements["rotor_max_radius_mm"], 18.0)
        self.assertLess(measurements["rotor_max_radius_mm"], 19.0)
        self.assertAlmostEqual(
            measurements["envelope_clearance_mm"], 0.8137, delta=0.01
        )

    def test_rotor_is_one_connected_solid(self):
        rotor = self.result.report.measurements["rotor"]
        self.assertTrue(rotor["is_valid"])
        self.assertEqual(rotor["solid_count"], 1)
        self.assertGreater(rotor["volume_mm3"], 0.0)

    def test_housing_measured_dimensions(self):
        housing = self.result.report.measurements["housing"]
        self.assertTrue(housing["is_valid"])
        self.assertEqual(housing["solid_count"], 1)
        self.assertAlmostEqual(housing["bbox"]["x_size"], 40.0, places=3)
        self.assertAlmostEqual(housing["bbox"]["y_size"], 40.0, places=3)
        self.assertAlmostEqual(housing["bbox"]["z_size"], 10.0, places=3)
        self.assertIn(19.0, [round(v, 3) for v in housing["cylindrical_radii_mm"]])

    def test_blade_count_and_thickness(self):
        self.assertEqual(self.result.report.measurements["blade_count_constructed"], 5)
        thickness = self.result.report.measurements["min_measured_section_thickness_mm"]
        self.assertGreaterEqual(thickness, 0.6)

    def test_experiment_record(self):
        record_path = self.result.artifacts["experiment_json"]
        record = json.loads(record_path.read_text(encoding="utf-8"))
        self.assertEqual(record["experiment_id"], "B0")
        self.assertIsNone(record["parent_experiment"])
        self.assertEqual(record["validation_status"], "passed")
        self.assertEqual(record["decision"], "baseline")
        self.assertTrue(record["geometry_hash"].startswith("sha256:"))
        self.assertIn("parameters", record)
        self.assertIn("generator", record)
        self.assertIn("metrics", record)

    def test_validation_report_status(self):
        report = json.loads(
            self.result.artifacts["validation_json"].read_text(encoding="utf-8")
        )
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["summary"]["fail"], 0)


@unittest.skipUnless(freecad_available(), "FreeCAD Python modules are unavailable")
class TestReproducibility(unittest.TestCase):
    def test_same_config_same_geometry_hash(self):
        from cad_autoresearch.cad.generator import generate_baseline
        from cad_autoresearch.evaluation.report import geometry_hash

        config = load_config(BASELINE)
        with tempfile.TemporaryDirectory(prefix="fan_b0_repro_") as tmp:
            root = Path(tmp)
            first = generate_baseline(
                BASELINE,
                output_dir=root / "a" / "B0",
                experiments_dir=root / "a" / "experiments",
                render=False,
            )
            second = generate_baseline(
                BASELINE,
                output_dir=root / "b" / "B0",
                experiments_dir=root / "b" / "experiments",
                render=False,
            )
            self.assertEqual(
                first.experiment["geometry_hash"], second.experiment["geometry_hash"]
            )
            self.assertEqual(
                first.experiment["geometry_hash"], geometry_hash(config)
            )


if __name__ == "__main__":
    unittest.main()
