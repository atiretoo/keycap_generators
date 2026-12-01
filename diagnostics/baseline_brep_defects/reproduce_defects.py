"""Reproduce BRep, CadQuery, and slicer defects on keycap_playground_web and sculpt-keycaps."""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import cadquery as cq

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.paths import keycap_playground_web_dir, sculpt_keycaps_dir

PRUSASLICER_CANDIDATES = [
    shutil.which("prusa-slicer-console"),
    shutil.which("prusa-slicer"),
    r"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe",
]


def find_prusaslicer() -> str | None:
    for cand in PRUSASLICER_CANDIDATES:
        if cand and Path(cand).exists():
            return cand
    return None


def audit_shape(shape: cq.Shape) -> dict:
    """Return OCCT topology audit metrics for a CadQuery Shape or Compound."""
    solids = shape.Solids()
    faces = shape.Faces()
    edges = shape.Edges()
    slivers = [f for f in faces if f.Area() < 0.01]
    short_edges = [e for e in edges if e.Length() < 0.1]
    nurbs_faces = [f for f in faces if f.geomType() == "BSPLINE"]
    bb = shape.BoundingBox()
    return {
        "is_valid": bool(shape.isValid()),
        "solid_count": len(solids),
        "face_count": len(faces),
        "edge_count": len(edges),
        "sliver_faces_lt_0_01_mm2": len(slivers),
        "short_edges_lt_0_1_mm": len(short_edges),
        "nurbs_faces": len(nurbs_faces),
        "volume_mm3": round(float(shape.Volume()), 3),
        "bbox": {
            "xmin": round(bb.xmin, 3),
            "xmax": round(bb.xmax, 3),
            "ymin": round(bb.ymin, 3),
            "ymax": round(bb.ymax, 3),
            "zmin": round(bb.zmin, 3),
            "zmax": round(bb.zmax, 3),
            "xlen": round(bb.xlen, 3),
            "ylen": round(bb.ylen, 3),
            "zlen": round(bb.zlen, 3),
        },
    }


def run_prusaslicer_info(stl_path: Path, exe: str | None) -> dict:
    if not exe:
        return {"available": False}
    proc = subprocess.run(
        [exe, "--info", str(stl_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    return {
        "available": True,
        "returncode": proc.returncode,
        "stdout": proc.stdout.strip(),
        "stderr": proc.stderr.strip(),
    }


def export_and_audit(
    name: str,
    wp_or_shape: cq.Workplane | cq.Shape,
    out_dir: Path,
    prusaslicer_exe: str | None,
    elapsed_s: float,
) -> dict:
    shape = (
        wp_or_shape
        if isinstance(wp_or_shape, cq.Shape)
        else cq.Compound.makeCompound(wp_or_shape.vals())
        if len(wp_or_shape.vals()) > 1
        else wp_or_shape.val()
    )
    step_path = out_dir / f"{name}.step"
    stl_path = out_dir / f"{name}.stl"
    cq.exporters.export(shape, str(step_path))
    cq.exporters.export(
        shape,
        str(stl_path),
        cq.exporters.ExportTypes.STL,
        tolerance=0.01,
        angularTolerance=0.1,
    )
    return {
        "name": name,
        "elapsed_s": round(elapsed_s, 3),
        "step_path": str(step_path.relative_to(ROOT_DIR)),
        "stl_path": str(stl_path.relative_to(ROOT_DIR)),
        "topology": audit_shape(shape),
        "prusaslicer_info": run_prusaslicer_info(stl_path, prusaslicer_exe),
    }


def run_kpw_cases(out_dir: Path, prusaslicer_exe: str | None) -> list[dict]:
    kpw_backend = keycap_playground_web_dir() / "src" / "backend"
    sys.path.insert(0, str(kpw_backend))
    from keycap_generator.legends.legend import _draw_legend
    from keycap_generator.profiles.profiles import generate_keycap
    from keycap_generator.shapes.keycap import poly_keycap
    from keycap_generator.utilities import KEYCAP_ID, KeyUnit

    results: list[dict] = []

    # Case 1: poly_keycap with default positive wall_thickness=1.5 -> shells OUTWARD
    t0 = time.perf_counter()
    try:
        assy1 = poly_keycap(
            heightZ=7.4,
            widthU=KeyUnit.U1,
            heightU=KeyUnit.U1,
            dish_thickness=3.0,
            top_difference=6.0,
            stem_inside_tolerance=0.18,
            cross_height=4.0,
            preprocessing=False,
        )
        results.append(
            export_and_audit(
                "kpw_default_outward_shell",
                assy1.objects[KEYCAP_ID].obj,
                out_dir,
                prusaslicer_exe,
                time.perf_counter() - t0,
            )
        )
    except Exception as exc:
        results.append(
            {
                "name": "kpw_default_outward_shell",
                "elapsed_s": round(time.perf_counter() - t0, 3),
                "error": f"{type(exc).__name__}: {exc}",
            }
        )

    # Case 2: DSA 1u + EMBOSSED legend via worker.fullGenerator
    t0 = time.perf_counter()
    from keycap_generator.generate.worker import fullGenerator
    from keycap_generator.utilities import Tasks

    assy2, key_h2 = generate_keycap(
        key_profile="dsa",
        widthU=KeyUnit.U1,
        heightU=KeyUnit.U1,
        stem_inside_tolerance=0.18,
        row=1,
        preprocessing=False,
    )
    font_path = str(
        keycap_playground_web_dir() / "templates" / "think" / "ChakraPetch-Bold.ttf"
    )
    job = {
        "legend_list": [
            {
                "legend": "A",
                "fontPath": font_path,
                "font_size": 5.0,
                "trans": (0, 0, 0),
                "rotation": (0, 0, 0),
                "halign": "center",
                "valign": "center",
            }
        ],
        "keycapShape": "dsa_1u",
        "primaryKey": "A",
        "hash": "h1",
        "taskValue": Tasks.EMBOSSED,
        "row": 1,
        "index": 0,
        "spillRow": 0,
        "widthU": KeyUnit.U1,
        "heightU": KeyUnit.U1,
        "layoutIndex": 0,
    }
    res2 = fullGenerator(
        job, "think", "iso", "dsa", 0.5, {"dsa_1u": (assy2, key_h2)}, [Tasks.EMBOSSED], str(out_dir)
    )
    embossed = res2[0][0].objects[KEYCAP_ID].obj
    results.append(
        export_and_audit(
            "kpw_dsa_embossed_floating",
            embossed,
            out_dir,
            prusaslicer_exe,
            time.perf_counter() - t0,
        )
    )

    # Case 3: Think ISO Enter -> post-shell side_fillet + sequential corner fillets
    t0 = time.perf_counter()
    assy3, _ = generate_keycap(
        key_profile="think",
        widthU=KeyUnit.ISO_ENTER,
        heightU=KeyUnit.U1,
        stem_inside_tolerance=0.18,
        row=1,
        preprocessing=False,
    )
    results.append(
        export_and_audit(
            "kpw_iso_enter_post_shell_fillet",
            assy3.objects[KEYCAP_ID].obj,
            out_dir,
            prusaslicer_exe,
            time.perf_counter() - t0,
        )
    )

    # Case 4: Think 2.25u stabilized -> flush stem_cut union + loop stabilizer fillets
    t0 = time.perf_counter()
    assy4, _ = generate_keycap(
        key_profile="think",
        widthU=KeyUnit.U225,
        heightU=KeyUnit.U1,
        stem_inside_tolerance=0.18,
        row=1,
        preprocessing=False,
    )
    results.append(
        export_and_audit(
            "kpw_think_2_25u_flush_stem_cut",
            assy4.objects[KEYCAP_ID].obj,
            out_dir,
            prusaslicer_exe,
            time.perf_counter() - t0,
        )
    )

    return results


def load_sculpt_module():
    sculpt_file = sculpt_keycaps_dir() / "Sculpt_keycaps_v2.py"
    spec = importlib.util.spec_from_file_location("sculpt_v2", sculpt_file)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sculpt_v2"] = mod
    spec.loader.exec_module(mod)
    return mod


def run_sculpt_cases(out_dir: Path, prusaslicer_exe: str | None) -> list[dict]:
    mod = load_sculpt_module()
    results: list[dict] = []

    # Case 1: Single sculpted keycap with inner label, homing bump, stem, and SLA wedge
    t0 = time.perf_counter()
    solids = mod.build_keycap(
        mod.KC,
        mod.SC,
        face_offset=(0.0, 0.0, mod.LC.max_height),
        face_angle=(8.0, 0.0, 0.0),
        dimple_depth=mod.LC.dimple_depth,
        n=mod.KC.slices,
        unit=1.0,
        boot=(mod.LC.boot_keycap, mod.LC.boot_stem),
        face_tilt=mod.LC.face_tilt,
        homing_bump=True,
        inner_label="A1",
    )
    min_z = min(s.BoundingBox().zmin for s in solids)
    if min_z < -0.001:
        solids = [mod.translate_solid(s, 0, 0, -min_z) for s in solids]
    comp = cq.Compound.makeCompound(solids)
    results.append(
        export_and_audit(
            "sculpt_single_label_homing",
            comp,
            out_dir,
            prusaslicer_exe,
            time.perf_counter() - t0,
        )
    )

    # Case 2: Empty layout crash (KEY_HEIGHT all 0.0 -> makeCompound([]))
    zero_heights = [[0.0] * len(row) for row in mod.KEY_HEIGHT]
    orig_thumbs = mod.THUMB_HEIGHTS
    mod.THUMB_HEIGHTS = (0.0,) * len(orig_thumbs)
    try:
        mod.build_layout(
            sidemask=1,
            include_fn=False,
            key_height=zero_heights,
        )
        results.append({"name": "sculpt_empty_layout_crash", "error": None})
    except Exception as exc:
        results.append(
            {
                "name": "sculpt_empty_layout_crash",
                "error": f"{type(exc).__name__}: {exc}",
            }
        )
    finally:
        mod.THUMB_HEIGHTS = orig_thumbs

    # Case 3: Zero-margin corner radius (make_rounded_rect_wire(10, 10, 5.0))
    try:
        w = mod.make_rounded_rect_wire(10.0, 10.0, 5.0)
        results.append(
            {
                "name": "sculpt_zero_margin_corner_radius",
                "error": None,
                "wire_valid": bool(w.isValid()),
            }
        )
    except Exception as exc:
        results.append(
            {
                "name": "sculpt_zero_margin_corner_radius",
                "error": f"{type(exc).__name__}: {exc}",
            }
        )

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["before", "after"], default="before")
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent
    out_dir = base_dir / "outputs" / args.mode
    out_dir.mkdir(parents=True, exist_ok=True)
    exe = find_prusaslicer()

    report = {
        "mode": args.mode,
        "prusaslicer_exe": exe,
        "keycap_playground_web": run_kpw_cases(out_dir, exe),
        "sculpt_keycaps": run_sculpt_cases(out_dir, exe),
    }

    metrics_path = out_dir / "metrics.json"
    metrics_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote {metrics_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
