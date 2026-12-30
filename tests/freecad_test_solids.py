"""Headless FreeCAD tests for gear profile and solid generation."""

from __future__ import annotations

import math
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import freecad

_NAMESPACE_DIR = os.path.join(ROOT, "freecad")
if _NAMESPACE_DIR not in list(getattr(freecad, "__path__", [])):
    freecad.__path__.append(_NAMESPACE_DIR)

from freecad.Gears.gear_math import GearParameters, compute_geometry
from freecad.Gears.profile import transverse_profile_points
from freecad.Gears.solid import build_gear_shape


def _params(**overrides):
    values = dict(
        normal_module=2.0,
        teeth=20,
        normal_pressure_angle_deg=20.0,
        helix_angle_deg=0.0,
        face_width=10.0,
        internal=False,
        profile_shift=0.0,
        bore_diameter=8.0,
        outer_diameter=0.0,
        addendum_coefficient=1.0,
        dedendum_coefficient=1.25,
        root_fillet_coefficient=0.38,
        backlash=0.0,
        involute_points=12,
    )
    values.update(overrides)
    return GearParameters(**values)


class ProfileTests(unittest.TestCase):
    def test_external_profile_is_closed_and_matches_tip_radius(self):
        geom = compute_geometry(_params())
        points = transverse_profile_points(geom)
        self.assertGreater(len(points), geom.parameters.teeth * 8)
        self.assertAlmostEqual(points[0][0], points[-1][0], places=6)
        self.assertAlmostEqual(points[0][1], points[-1][1], places=6)
        max_r = max(math.hypot(x, y) for x, y in points)
        self.assertAlmostEqual(max_r, geom.tip_radius, places=3)

    def test_internal_profile_matches_root_radius(self):
        geom = compute_geometry(
            _params(internal=True, teeth=40, bore_diameter=0.0, outer_diameter=96.0)
        )
        points = transverse_profile_points(geom)
        max_r = max(math.hypot(x, y) for x, y in points)
        min_r = min(math.hypot(x, y) for x, y in points)
        self.assertAlmostEqual(max_r, geom.root_radius, places=3)
        self.assertAlmostEqual(min_r, geom.tip_radius, places=3)


class SolidTests(unittest.TestCase):
    def _assert_single_solid(self, shape):
        self.assertFalse(shape.isNull())
        self.assertEqual(len(shape.Solids), 1)
        self.assertGreater(shape.Volume, 0.0)

    def test_external_spur_with_bore(self):
        geom = compute_geometry(_params())
        shape = build_gear_shape(geom)
        self._assert_single_solid(shape)
        bbox = shape.BoundBox
        self.assertAlmostEqual(bbox.ZLength, 10.0, places=3)
        self.assertAlmostEqual(bbox.XLength, geom.tip_diameter, delta=0.4)
        self.assertAlmostEqual(bbox.YLength, geom.tip_diameter, delta=0.4)

    def test_external_helical(self):
        geom = compute_geometry(_params(helix_angle_deg=15.0, bore_diameter=0.0))
        shape = build_gear_shape(geom)
        self._assert_single_solid(shape)
        bbox = shape.BoundBox
        self.assertAlmostEqual(bbox.ZLength, 10.0, places=3)
        self.assertGreater(bbox.XLength, geom.reference_diameter)

    def test_internal_spur(self):
        geom = compute_geometry(
            _params(internal=True, teeth=40, bore_diameter=0.0, outer_diameter=96.0)
        )
        shape = build_gear_shape(geom)
        self._assert_single_solid(shape)
        bbox = shape.BoundBox
        self.assertAlmostEqual(bbox.ZLength, 10.0, places=3)
        self.assertAlmostEqual(bbox.XLength, 96.0, delta=0.4)

    def test_internal_helical(self):
        geom = compute_geometry(
            _params(
                internal=True,
                teeth=40,
                helix_angle_deg=-20.0,
                bore_diameter=0.0,
                outer_diameter=96.0,
            )
        )
        shape = build_gear_shape(geom)
        self._assert_single_solid(shape)
        self.assertAlmostEqual(shape.BoundBox.ZLength, 10.0, places=3)

    def test_bore_reduces_volume(self):
        solid = build_gear_shape(compute_geometry(_params(bore_diameter=0.0)))
        bored = build_gear_shape(compute_geometry(_params(bore_diameter=8.0)))
        self.assertLess(bored.Volume, solid.Volume)


suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
result = unittest.TextTestRunner(verbosity=2, stream=sys.stdout).run(suite)
if not result.wasSuccessful():
    raise SystemExit(1)
