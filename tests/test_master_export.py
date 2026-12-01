"""Unit tests for master validation and adaptive 3MF export."""

import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import cadquery as cq

from src.master_export import (
    PROFILE_ARCHIVE_PATH,
    _extract_shape,
    export_adaptive_3mf,
    format_layer_height_profile,
    seat_on_bed,
    validate_master,
)


def _box(xlen: float, ylen: float, zlen: float, zmin: float = 0.0) -> cq.Workplane:
    """Create an axis-aligned box whose bottom face is at ``zmin``."""
    return cq.Workplane("XY").box(xlen, ylen, zlen).translate((0, 0, zmin + zlen / 2.0))


class TestValidateMaster(unittest.TestCase):
    def test_valid_seated_1u_box(self):
        shape = _box(30.0, 20.0, 10.0, zmin=0.0)
        report = validate_master(shape, container="1u")

        self.assertTrue(report.is_valid)
        self.assertEqual(report.solid_count, 1)
        self.assertEqual(report.errors, ())
        self.assertAlmostEqual(report.zmin, 0.0, places=9)
        self.assertTrue(report.container_fits)
        self.assertEqual(report.container_name, "1u")

    def test_unseated_box_reports_seating_error_then_seats(self):
        shape = _box(10.0, 10.0, 10.0, zmin=2.0)
        report = validate_master(shape)

        self.assertFalse(report.is_valid)
        self.assertAlmostEqual(report.zmin, 2.0, places=9)
        self.assertTrue(
            any("seat" in error.lower() for error in report.errors),
            msg=f"Expected a seating error, got {report.errors!r}",
        )

        seated = seat_on_bed(shape)
        seated_report = validate_master(seated)

        self.assertAlmostEqual(seated.BoundingBox().zmin, 0.0, places=9)
        self.assertEqual(seated_report.errors, ())
        self.assertTrue(seated_report.is_valid)

    def test_two_solid_compound_is_invalid(self):
        left = _box(10.0, 10.0, 10.0)
        right = _box(10.0, 10.0, 10.0).translate((20.0, 0.0, 0.0))
        compound = cq.Compound.makeCompound(
            [_extract_shape(left), _extract_shape(right)]
        )

        report = validate_master(compound)

        self.assertEqual(report.solid_count, 2)
        self.assertFalse(report.is_valid)
        self.assertNotEqual(report.errors, ())


class TestContainerFit(unittest.TestCase):
    def test_1_75u_2u_container_accepts_40x20(self):
        report = validate_master(_box(40.0, 20.0, 8.0), container="1.75u-2u")

        self.assertTrue(report.is_valid)
        self.assertTrue(report.container_fits)
        self.assertEqual(report.errors, ())

    def test_1_75u_2u_container_rejects_50x35(self):
        report = validate_master(_box(50.0, 35.0, 8.0), container="1.75u-2u")

        self.assertFalse(report.is_valid)
        self.assertFalse(report.container_fits)
        self.assertNotEqual(report.errors, ())

    def test_unknown_container_raises_value_error(self):
        with self.assertRaises(ValueError):
            validate_master(_box(10.0, 10.0, 5.0), container="not-a-container")


class TestAdaptiveExport(unittest.TestCase):
    def test_layer_height_profile_formatting(self):
        text = format_layer_height_profile([0.2, 0.1, 0.05])

        self.assertEqual(text, "object_id=1|0.200000;0.100000;0.050000")

    def test_export_adaptive_3mf_mocks_prusaslicer(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            step_path = tmp_path / "master.step"
            out_path = tmp_path / "master.3mf"

            cq.exporters.export(_box(10.0, 10.0, 5.0), str(step_path))
            self.assertTrue(step_path.is_file())

            def fake_slicer(command, **kwargs):
                # The real slicer would write the 3MF; emulate that with a
                # minimal valid ZIP archive.
                self.assertIn("--export-3mf", command)
                self.assertIn("--output", command)
                self.assertIn(str(step_path), command)
                with zipfile.ZipFile(out_path, "w") as archive:
                    archive.writestr("3D/3dmodel.model", "<model/>")
                return subprocess.CompletedProcess(command, 0, "", "")

            fake_profile = lambda *args, **kwargs: [0.2, 0.1, 0.05]

            with mock.patch(
                "src.master_export.find_prusaslicer",
                return_value="prusa-slicer-console",
            ), mock.patch(
                "src.master_export.subprocess.run", side_effect=fake_slicer
            ) as run_mock, mock.patch(
                "src.master_export.generate_adaptive_layer_heights",
                side_effect=fake_profile,
            ):
                result = export_adaptive_3mf(step_path, out_path)

            self.assertEqual(result, out_path)
            self.assertEqual(run_mock.call_count, 1)
            self.assertTrue(out_path.is_file())

            with zipfile.ZipFile(out_path, "r") as archive:
                profile_text = archive.read(PROFILE_ARCHIVE_PATH).decode("utf-8")
                self.assertIn("3D/3dmodel.model", archive.namelist())

            self.assertEqual(
                profile_text,
                "object_id=1|0.200000;0.100000;0.050000",
            )

    def test_export_rejects_missing_slicer(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            step_path = tmp_path / "master.step"
            out_path = tmp_path / "master.3mf"
            cq.exporters.export(_box(10.0, 10.0, 5.0), str(step_path))

            with mock.patch(
                "src.master_export.find_prusaslicer", return_value=None
            ):
                with self.assertRaises(FileNotFoundError):
                    export_adaptive_3mf(step_path, out_path)


if __name__ == "__main__":
    unittest.main()
