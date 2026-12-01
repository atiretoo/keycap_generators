"""Validation and adaptive-3MF export helpers for print-ready keycap masters.

The adaptive layer-height implementation lives in the sibling
``keycap_playground_web`` checkout.  It is imported dynamically from that
repository at runtime; no source files are copied into this project.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence

import cadquery as cq

from src import paths

# Standard No-Hassle container inner footprints: (max_x, max_y) in mm.
CONTAINER_SPECS: dict[str, tuple[float, float]] = {
    "1u": (32.0, 32.0),
    "1.75u-2u": (47.9, 32.0),
    "2.25u": (55.9, 32.0),
}

SLIVER_FACE_AREA = 0.01
SHORT_EDGE_LENGTH = 0.1

PROFILE_ARCHIVE_PATH = "Metadata/Slic3r_PE_layer_heights_profile.txt"


@dataclass(frozen=True)
class ValidationReport:
    is_valid: bool
    solid_count: int
    sliver_faces: int
    short_edges: int
    zmin: float
    xlen: float
    ylen: float
    zlen: float
    container_name: str | None
    container_fits: bool | None
    errors: tuple[str, ...]
    warnings: tuple[str, ...]


def _extract_shape(shape_or_wp: cq.Workplane | cq.Shape) -> cq.Shape:
    """Return a single :class:`cadquery.Shape` from a shape or workplane."""
    if isinstance(shape_or_wp, cq.Workplane):
        vals = list(shape_or_wp.vals())
        if not vals:
            raise ValueError("Cannot extract a shape from an empty Workplane.")
        if len(vals) == 1:
            return vals[0]
        return cq.Compound.makeCompound(vals)

    if isinstance(shape_or_wp, cq.Shape):
        return shape_or_wp

    raise TypeError(
        "Expected a cadquery.Workplane or cadquery.Shape, "
        f"got {type(shape_or_wp)!r}."
    )


def validate_master(
    shape_or_wp: cq.Workplane | cq.Shape,
    container: str | None = None,
    seat_tolerance: float = 0.01,
) -> ValidationReport:
    """Validate a print-ready master solid and optionally its container fit."""
    shape = _extract_shape(shape_or_wp)
    bb = shape.BoundingBox()

    errors: list[str] = []
    warnings: list[str] = []

    if not shape.isValid():
        errors.append("Shape is not a valid BRep.")

    solid_count = len(shape.Solids())
    if solid_count != 1:
        errors.append(f"Expected exactly 1 solid, found {solid_count}.")

    if abs(bb.zmin) > seat_tolerance:
        errors.append(
            "Master is not seated on the print bed: "
            f"zmin={bb.zmin:.6g} mm is outside +/-{seat_tolerance:g} mm. "
            "Seat the master with seat_on_bed() before export."
        )

    sliver_faces = sum(1 for face in shape.Faces() if face.Area() < SLIVER_FACE_AREA)
    if sliver_faces:
        warnings.append(
            f"Found {sliver_faces} sliver face(s) with area < {SLIVER_FACE_AREA:g} mm^2."
        )

    short_edges = sum(
        1 for edge in shape.Edges() if edge.Length() < SHORT_EDGE_LENGTH
    )
    if short_edges:
        warnings.append(
            f"Found {short_edges} short edge(s) with length < {SHORT_EDGE_LENGTH:g} mm."
        )

    container_name: str | None = container
    container_fits: bool | None = None

    if container is not None:
        if container not in CONTAINER_SPECS:
            valid = ", ".join(CONTAINER_SPECS)
            raise ValueError(
                f"Unknown container {container!r}. Expected one of: {valid}."
            )

        max_x, max_y = CONTAINER_SPECS[container]
        container_fits = (
            bb.xlen <= max_x and bb.ylen <= max_y
        ) or (
            bb.ylen <= max_x and bb.xlen <= max_y
        )

        if not container_fits:
            errors.append(
                f"Master footprint {bb.xlen:.2f} x {bb.ylen:.2f} mm does not fit "
                f"container {container!r} ({max_x:g} x {max_y:g} mm)."
            )

    return ValidationReport(
        is_valid=not errors,
        solid_count=solid_count,
        sliver_faces=sliver_faces,
        short_edges=short_edges,
        zmin=bb.zmin,
        xlen=bb.xlen,
        ylen=bb.ylen,
        zlen=bb.zlen,
        container_name=container_name,
        container_fits=container_fits,
        errors=tuple(errors),
        warnings=tuple(warnings),
    )


def seat_on_bed(shape_or_wp: cq.Workplane | cq.Shape) -> cq.Shape:
    """Translate a shape so its lowest point is exactly at ``Z = 0``."""
    shape = _extract_shape(shape_or_wp)
    bb = shape.BoundingBox()
    return shape.translate((0, 0, -bb.zmin))


def find_prusaslicer() -> str | None:
    """Locate the PrusaSlicer console executable, if installed."""
    for executable in ("prusa-slicer-console", "prusa-slicer"):
        found = shutil.which(executable)
        if found:
            return found

    windows_default = Path(
        r"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe"
    )
    if windows_default.is_file():
        return str(windows_default)
    return None


def keycap_playground_web_dir() -> Path:
    """Resolve the sibling ``keycap_playground_web`` checkout at call time."""
    return paths.keycap_playground_web_dir()


def _load_module_from_file(path: Path, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load Python module from {path}.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _load_adaptive_layer_heights() -> Callable[..., list[float]]:
    """Dynamically import ``generate_adaptive_layer_heights`` from the web repo."""
    backend_dir = keycap_playground_web_dir() / "src" / "backend"
    if not backend_dir.is_dir():
        raise FileNotFoundError(
            "Could not find keycap_playground_web backend directory: "
            f"{backend_dir}"
        )

    candidates = (
        backend_dir / "keycap_generator" / "export2Disk" / "variable_height.py",
        backend_dir / "variable_height.py",
        backend_dir / "adaptive_layer_height.py",
        backend_dir / "keycap_generator" / "export2Disk" / "adaptive_layer_height.py",
    )

    for index, candidate in enumerate(candidates):
        if not candidate.is_file():
            continue
        module = _load_module_from_file(
            candidate, f"_keycap_adaptive_layer_heights_{index}"
        )
        func = getattr(module, "generate_adaptive_layer_heights", None)
        if callable(func):
            return func

    # Fall back to discovering a module that defines the function.
    for index, candidate in enumerate(sorted(backend_dir.rglob("*.py"))):
        if candidate.name.startswith("__"):
            continue
        try:
            source = candidate.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if "def generate_adaptive_layer_heights" not in source:
            continue
        module = _load_module_from_file(
            candidate, f"_keycap_adaptive_layer_heights_found_{index}"
        )
        func = getattr(module, "generate_adaptive_layer_heights", None)
        if callable(func):
            return func

    raise ImportError(
        "Could not find generate_adaptive_layer_heights under "
        f"{backend_dir}. Set KEYCAP_PLAYGROUND_WEB_DIR or run "
        "scripts/setup_repos.ps1."
    )


def generate_adaptive_layer_heights(
    obj: cq.Workplane,
    *,
    first_layer_height: float = 0.2,
    min_layer_height: float = 0.05,
    layer_height: float = 0.10,
    max_layer_height: float = 0.20,
    quality_speed_factor: float = 0.5,
) -> list[float]:
    """Call the dynamically loaded adaptive layer-height implementation."""
    func = _load_adaptive_layer_heights()
    return func(
        obj,
        first_layer_height=first_layer_height,
        min_layer_height=min_layer_height,
        layer_height=layer_height,
        max_layer_height=max_layer_height,
        quality_speed_factor=quality_speed_factor,
    )


def compute_adaptive_profile(
    shape_or_wp: cq.Workplane | cq.Shape,
    *,
    first_layer_height: float = 0.2,
    min_layer_height: float = 0.05,
    layer_height: float = 0.10,
    max_layer_height: float = 0.20,
    quality_speed_factor: float = 0.5,
) -> list[float]:
    """Compute the adaptive layer-height profile for a master shape."""
    shape = _extract_shape(shape_or_wp)
    workplane = cq.Workplane("XY").newObject([shape])
    return generate_adaptive_layer_heights(
        workplane,
        first_layer_height=first_layer_height,
        min_layer_height=min_layer_height,
        layer_height=layer_height,
        max_layer_height=max_layer_height,
        quality_speed_factor=quality_speed_factor,
    )


def format_layer_height_profile(
    profile: Iterable[float],
    object_id: int = 1,
) -> str:
    """Format a PrusaSlicer ``Slic3r_PE_layer_heights_profile.txt`` payload."""
    values = ";".join(f"{float(value):.6f}" for value in profile)
    return f"object_id={object_id}|{values}"


def _inject_text_into_zip(zip_path: Path, member_name: str, text: str) -> None:
    """Add or replace a text member in a ZIP archive."""
    tmp_path = zip_path.with_name(zip_path.name + ".tmp")
    try:
        with zipfile.ZipFile(zip_path, "r") as source, zipfile.ZipFile(
            tmp_path, "w", zipfile.ZIP_DEFLATED
        ) as target:
            for item in source.infolist():
                if item.filename == member_name:
                    continue
                target.writestr(item, source.read(item.filename))
            target.writestr(member_name, text)
        os.replace(tmp_path, zip_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def export_adaptive_3mf(
    step_path: Path,
    out_3mf_path: Path,
    *,
    first_layer_height: float = 0.2,
    min_layer_height: float = 0.05,
    layer_height: float = 0.10,
    max_layer_height: float = 0.20,
    quality_speed_factor: float = 0.5,
) -> Path:
    """Slice a STEP file to 3MF and inject an adaptive layer-height profile."""
    step_path = Path(step_path)
    out_3mf_path = Path(out_3mf_path)
    out_3mf_path.parent.mkdir(parents=True, exist_ok=True)

    slicer = find_prusaslicer()
    if slicer is None:
        raise FileNotFoundError(
            "PrusaSlicer console executable was not found. Install PrusaSlicer "
            "or ensure 'prusa-slicer-console' is on PATH."
        )

    result = subprocess.run(
        [
            slicer,
            "--export-3mf",
            "--output",
            str(out_3mf_path),
            str(step_path),
        ],
        capture_output=True,
        text=True,
    )

    returncode = getattr(result, "returncode", 0)
    if returncode:
        stderr = getattr(result, "stderr", "")
        raise RuntimeError(
            f"PrusaSlicer failed to export {out_3mf_path} "
            f"(exit code {returncode}): {stderr}"
        )

    if not out_3mf_path.is_file():
        raise FileNotFoundError(
            f"PrusaSlicer did not create expected output: {out_3mf_path}"
        )

    imported = cq.importers.importStep(str(step_path))
    profile = compute_adaptive_profile(
        imported,
        first_layer_height=first_layer_height,
        min_layer_height=min_layer_height,
        layer_height=layer_height,
        max_layer_height=max_layer_height,
        quality_speed_factor=quality_speed_factor,
    )
    _inject_text_into_zip(
        out_3mf_path,
        PROFILE_ARCHIVE_PATH,
        format_layer_height_profile(profile),
    )
    return out_3mf_path


def _print_report(report: ValidationReport) -> None:
    print(
        "Master: "
        f"valid={report.is_valid} "
        f"solids={report.solid_count} "
        f"size={report.xlen:.2f}x{report.ylen:.2f}x{report.zlen:.2f} mm "
        f"zmin={report.zmin:.6g} mm "
        f"sliver_faces={report.sliver_faces} "
        f"short_edges={report.short_edges}"
    )
    if report.container_name is not None:
        print(
            f"Container {report.container_name!r}: "
            f"fits={report.container_fits}"
        )
    for warning in report.warnings:
        print(f"WARNING: {warning}")
    for error in report.errors:
        print(f"ERROR: {error}", file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    """Command-line entry point for master validation and adaptive export."""
    parser = argparse.ArgumentParser(
        description="Validate a print-ready master STEP and export adaptive 3MF."
    )
    parser.add_argument("--input", required=True, type=Path, help="Input STEP file.")
    parser.add_argument(
        "--seat",
        action="store_true",
        help="Translate the model so its lowest point is at Z=0 before validation.",
    )
    parser.add_argument(
        "--container",
        choices=list(CONTAINER_SPECS),
        default=None,
        help="Optional standard No-Hassle container to validate against.",
    )
    parser.add_argument(
        "--to-3mf",
        type=Path,
        default=None,
        metavar="OUT_3MF",
        help="Export an adaptive-layer-height 3MF to this path.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return a non-zero exit code when validation errors are present.",
    )
    args = parser.parse_args(argv)

    imported = cq.importers.importStep(str(args.input))
    shape = seat_on_bed(imported) if args.seat else _extract_shape(imported)

    report = validate_master(shape, container=args.container)
    _print_report(report)

    if args.to_3mf is not None:
        if args.seat:
            with tempfile.TemporaryDirectory() as tmp_dir:
                seated_step = Path(tmp_dir) / "master_seated.step"
                cq.exporters.export(shape, str(seated_step))
                export_adaptive_3mf(seated_step, args.to_3mf)
        else:
            export_adaptive_3mf(args.input, args.to_3mf)

    if args.strict and report.errors:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
