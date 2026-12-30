"""Unit tests for ISO cylindrical gear calculations."""

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "freecad" / "Gears"))

import gear_math  # noqa: E402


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
        involute_points=16,
    )
    values.update(overrides)
    return gear_math.GearParameters(**values)


class GearMathTests(unittest.TestCase):
    def test_spur_reference_diameter_is_module_times_teeth(self):
        geom = gear_math.compute_geometry(_params())
        self.assertAlmostEqual(geom.transverse_module, 2.0)
        self.assertAlmostEqual(geom.reference_diameter, 40.0)
        self.assertAlmostEqual(geom.tip_diameter, 44.0)
        self.assertAlmostEqual(geom.root_diameter, 35.0)

    def test_helical_transverse_module_and_pressure_angle(self):
        geom = gear_math.compute_geometry(_params(helix_angle_deg=15.0))
        beta = math.radians(15.0)
        self.assertAlmostEqual(geom.transverse_module, 2.0 / math.cos(beta))
        expected_alpha_t = math.degrees(math.atan(math.tan(math.radians(20.0)) / math.cos(beta)))
        self.assertAlmostEqual(geom.transverse_pressure_angle_deg, expected_alpha_t)
        self.assertAlmostEqual(geom.reference_diameter, 20 * 2.0 / math.cos(beta))

    def test_base_diameter_uses_transverse_pressure_angle(self):
        geom = gear_math.compute_geometry(_params())
        self.assertAlmostEqual(
            geom.base_diameter,
            geom.reference_diameter * math.cos(math.radians(20.0)),
        )

    def test_external_profile_shift_increases_tip_and_root(self):
        geom = gear_math.compute_geometry(_params(profile_shift=0.5))
        self.assertAlmostEqual(geom.tip_diameter, 40.0 + 2 * 2.0 * (1.0 + 0.5))
        self.assertAlmostEqual(geom.root_diameter, 40.0 - 2 * 2.0 * (1.25 - 0.5))

    def test_internal_tip_is_inside_and_root_is_outside(self):
        geom = gear_math.compute_geometry(
            _params(internal=True, teeth=40, bore_diameter=0.0, outer_diameter=96.0)
        )
        self.assertAlmostEqual(geom.reference_diameter, 80.0)
        self.assertAlmostEqual(geom.tip_diameter, 76.0)
        self.assertAlmostEqual(geom.root_diameter, 85.0)

    def test_external_normal_tooth_thickness(self):
        geom = gear_math.compute_geometry(_params())
        self.assertAlmostEqual(geom.normal_tooth_thickness, math.pi * 2.0 / 2.0)

    def test_positive_shift_thickens_external_tooth(self):
        geom = gear_math.compute_geometry(_params(profile_shift=0.4))
        expected = math.pi * 2.0 / 2.0 + 2 * 0.4 * 2.0 * math.tan(math.radians(20.0))
        self.assertAlmostEqual(geom.normal_tooth_thickness, expected)

    def test_internal_positive_shift_thins_tooth(self):
        geom = gear_math.compute_geometry(
            _params(internal=True, teeth=40, profile_shift=0.4, outer_diameter=96.0)
        )
        expected = math.pi * 2.0 / 2.0 - 2 * 0.4 * 2.0 * math.tan(math.radians(20.0))
        self.assertAlmostEqual(geom.normal_tooth_thickness, expected)

    def test_backlash_reduces_tooth_thickness(self):
        geom = gear_math.compute_geometry(_params(backlash=0.1))
        self.assertAlmostEqual(geom.normal_tooth_thickness, math.pi * 2.0 / 2.0 - 0.1)

    def test_rejects_non_positive_module(self):
        with self.assertRaises(gear_math.GearParameterError):
            gear_math.compute_geometry(_params(normal_module=0.0))

    def test_rejects_too_few_teeth(self):
        with self.assertRaises(gear_math.GearParameterError):
            gear_math.compute_geometry(_params(teeth=3))

    def test_rejects_excessive_helix_angle(self):
        with self.assertRaises(gear_math.GearParameterError):
            gear_math.compute_geometry(_params(helix_angle_deg=50.0))

    def test_rejects_bore_not_smaller_than_root(self):
        with self.assertRaises(gear_math.GearParameterError):
            gear_math.compute_geometry(_params(bore_diameter=35.0))

    def test_rejects_internal_outer_diameter_inside_root(self):
        with self.assertRaises(gear_math.GearParameterError):
            gear_math.compute_geometry(
                _params(internal=True, teeth=40, outer_diameter=84.0)
            )

    def test_warns_when_external_undercut_is_likely(self):
        geom = gear_math.compute_geometry(_params(teeth=8, profile_shift=0.0, bore_diameter=0.0))
        self.assertTrue(any("undercut" in warning.lower() for warning in geom.warnings))


if __name__ == "__main__":
    unittest.main()
