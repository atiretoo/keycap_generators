"""
Automated geometry validation tests for Parametric Keycap Generators.
"""

import unittest
import cadquery as cq
from src.params import (
    PART_WIDTH,
    PART_LENGTH,
    PART_HEIGHT,
)
from src.keycap import create_keycap, rotate_for_print


class TestGeometry(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.part_wp = create_keycap()
        cls.solid = cls.part_wp.val()
        cls.print_wp = rotate_for_print(cls.part_wp)
        cls.print_solid = cls.print_wp.val()

    def test_solid_validity(self):
        self.assertTrue(self.solid.isValid(), "CAD solid must be valid BRep")
        self.assertTrue(self.print_solid.isValid(), "Print-ready solid must be valid BRep")
        self.assertGreater(self.solid.Volume(), 0.0, "Volume must be positive")

    def test_bounding_box(self):
        bb = self.solid.BoundingBox()
        self.assertAlmostEqual(bb.xmax - bb.xmin, PART_WIDTH, places=2)
        self.assertAlmostEqual(bb.ymax - bb.ymin, PART_LENGTH, places=2)
        self.assertAlmostEqual(bb.zmax - bb.zmin, PART_HEIGHT, places=2)

    def test_print_ready_seating(self):
        bb = self.print_solid.BoundingBox()
        self.assertAlmostEqual(bb.zmin, 0.0, places=2, msg="Lowest point must sit on bed at Z = 0")


if __name__ == "__main__":
    unittest.main()
