"""
Parameters and configuration for keycap.
All dimensions are in millimeters (mm).
"""

import os

# Project root and output paths
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
EXPORTS_DIR = os.path.join(ROOT_DIR, "exports")

# Main Part Dimensions (adjust for your model)
PART_WIDTH = 20.0
PART_LENGTH = 30.0
PART_HEIGHT = 10.0

# Mesh tessellation tolerances for STL export
STL_TOLERANCE = 0.01          # Linear deflection (mm)
STL_ANGULAR_TOLERANCE = 0.1   # Angular deflection (radians)
