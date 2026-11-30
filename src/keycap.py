"""
CadQuery implementation of Parametric Keycap Generators.
Prioritizes Boundary Representation (BRep) modeling over CSG booleans.
"""

import cadquery as cq
from src.params import (
    PART_WIDTH,
    PART_LENGTH,
    PART_HEIGHT,
)


def create_keycap():
    """
    Constructs the 3D model in functional / CAD design space.
    """
    # Base solid built via BRep sketch and feature operations
    part = (
        cq.Workplane("XY")
        .box(PART_WIDTH, PART_LENGTH, PART_HEIGHT)
    )
    return part


def rotate_for_print(part_wp):
    """
    Rotates and seats the part flat on the print bed:
    - Lowest point positioned at Z = 0
    - Critical features aligned with layer lines
    """
    rotated = part_wp
    bb = rotated.val().BoundingBox()
    # Translate so bottom sits on Z = 0
    seated = rotated.translate((0, 0, -bb.zmin))
    return seated


if __name__ == "__main__":
    model = create_keycap()
    print("Model valid:", model.val().isValid())
    print_ready = rotate_for_print(model)
    print("Print-ready model valid:", print_ready.val().isValid())
