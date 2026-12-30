"""Unit tests for involute gear phasing."""

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "freecad" / "Gears"))

import gear_math  # noqa: E402
import gear_phase  # noqa: E402


def _params(**overrides):
    values = dict(
        normal_module=2.0,
        teeth=20,
        normal_pressure_angle_deg=20.0,
        helix_angle_deg=0.0,
        face_width=10.0,
        internal=False,
        profile_shift=0.0,
        bore_diameter=0.0,
        outer_diameter=0.0,
        addendum_coefficient=1.0,
        dedendum_coefficient=1.25,
        root_fillet_coefficient=0.38,
        backlash=0.0,
        involute_points=16,
    )
    values.update(overrides)
    return gear_math.GearParameters(**values)


def _pose(origin, params, axis=(0.0, 0.0, 1.0), x_axis=(1.0, 0.0, 0.0)):
    return gear_phase.pose_from_axes(origin, axis, x_axis, gear_math.compute_geometry(params))


class CompatibilityTests(unittest.TestCase):
    def test_accepts_external_spur_pair(self):
        gear_phase.check_compatibility(
            _pose((0.0, 0.0, 0.0), _params(teeth=20)),
            _pose((40.0, 0.0, 0.0), _params(teeth=30)),
        )

    def test_accepts_opposite_hand_helical_external_pair(self):
        gear_phase.check_compatibility(
            _pose((0.0, 0.0, 0.0), _params(helix_angle_deg=15.0)),
            _pose((50.0, 0.0, 0.0), _params(teeth=30, helix_angle_deg=-15.0)),
        )

    def test_accepts_same_hand_internal_pair(self):
        gear_phase.check_compatibility(
            _pose((0.0, 0.0, 0.0), _params(teeth=20, helix_angle_deg=12.0)),
            _pose(
                (20.0, 0.0, 0.0),
                _params(teeth=40, helix_angle_deg=12.0, internal=True, outer_diameter=96.0),
            ),
        )

    def test_rejects_module_mismatch(self):
        with self.assertRaises(gear_phase.GearPhaseError):
            gear_phase.check_compatibility(
                _pose((0.0, 0.0, 0.0), _params()),
                _pose((40.0, 0.0, 0.0), _params(normal_module=2.5, teeth=30)),
            )

    def test_rejects_pressure_angle_mismatch(self):
        with self.assertRaises(gear_phase.GearPhaseError):
            gear_phase.check_compatibility(
                _pose((0.0, 0.0, 0.0), _params()),
                _pose((40.0, 0.0, 0.0), _params(teeth=30, normal_pressure_angle_deg=25.0)),
            )

    def test_rejects_same_hand_external_helical_pair(self):
        with self.assertRaises(gear_phase.GearPhaseError):
            gear_phase.check_compatibility(
                _pose((0.0, 0.0, 0.0), _params(helix_angle_deg=15.0)),
                _pose((50.0, 0.0, 0.0), _params(teeth=30, helix_angle_deg=15.0)),
            )

    def test_rejects_internal_internal_pair(self):
        with self.assertRaises(gear_phase.GearPhaseError):
            gear_phase.check_compatibility(
                _pose((0.0, 0.0, 0.0), _params(teeth=40, internal=True, outer_diameter=96.0)),
                _pose((10.0, 0.0, 0.0), _params(teeth=50, internal=True, outer_diameter=120.0)),
            )

    def test_reversed_second_axis_flips_helix_hand_for_comparison(self):
        gear_phase.check_compatibility(
            _pose((0.0, 0.0, 0.0), _params(helix_angle_deg=15.0)),
            _pose(
                (50.0, 0.0, 10.0),
                _params(teeth=30, helix_angle_deg=15.0),
                axis=(0.0, 0.0, -1.0),
                x_axis=(1.0, 0.0, 0.0),
            ),
        )


class CenterDistanceTests(unittest.TestCase):
    def test_external_reference_distance_is_sum_of_reference_radii(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20))
        g2 = _pose((40.0, 0.0, 0.0), _params(teeth=30))
        self.assertAlmostEqual(gear_phase.reference_center_distance(g1, g2), 50.0)

    def test_internal_reference_distance_is_difference_of_reference_radii(self):
        pinion = _pose((0.0, 0.0, 0.0), _params(teeth=20))
        ring = _pose((20.0, 0.0, 0.0), _params(teeth=40, internal=True, outer_diameter=96.0))
        self.assertAlmostEqual(gear_phase.reference_center_distance(pinion, ring), 20.0)

    def test_zero_shift_operating_distance_equals_reference(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20))
        g2 = _pose((40.0, 0.0, 0.0), _params(teeth=30))
        self.assertAlmostEqual(
            gear_phase.operating_center_distance(g1, g2),
            gear_phase.reference_center_distance(g1, g2),
        )

    def test_external_operating_distance_follows_profile_shift(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20, profile_shift=0.2))
        g2 = _pose((40.0, 0.0, 0.0), _params(teeth=30, profile_shift=0.1))
        alpha_n = math.radians(20.0)
        alpha_t = alpha_n
        inv = math.tan(alpha_t) - alpha_t + 2.0 * math.tan(alpha_n) * 0.3 / 50.0
        alpha_wt = gear_phase.inverse_involute(inv)
        expected = 50.0 * math.cos(alpha_t) / math.cos(alpha_wt)
        self.assertAlmostEqual(gear_phase.operating_center_distance(g1, g2), expected)

    def test_internal_ring_must_have_more_teeth(self):
        with self.assertRaises(gear_phase.GearPhaseError):
            gear_phase.reference_center_distance(
                _pose((0.0, 0.0, 0.0), _params(teeth=40)),
                _pose((10.0, 0.0, 0.0), _params(teeth=40, internal=True, outer_diameter=96.0)),
            )

    def test_inverse_involute_of_zero_is_zero(self):
        self.assertEqual(gear_phase.inverse_involute(0.0), 0.0)


class ContactFrameTests(unittest.TestCase):
    def test_midplane_and_distance_for_aligned_spur_pair(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(face_width=10.0))
        g2 = _pose((40.0, 0.0, 0.0), _params(teeth=30, face_width=10.0))
        frame = gear_phase.build_contact_frame(g1, g2)
        self.assertAlmostEqual(frame.distance, 40.0)
        self.assertAlmostEqual(frame.local_z1, 5.0)
        self.assertAlmostEqual(frame.local_z2, 5.0)
        self.assertAlmostEqual(frame.center1[2], 5.0)

    def test_rejects_zero_axis_distance(self):
        g1 = _pose((0.0, 0.0, 0.0), _params())
        g2 = _pose((0.0, 0.0, 0.0), _params(teeth=30))
        with self.assertRaises(gear_phase.GearPhaseError):
            gear_phase.build_contact_frame(g1, g2)

    def test_rejects_no_face_overlap(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(face_width=10.0))
        g2 = _pose((40.0, 0.0, 12.0), _params(teeth=30, face_width=10.0))
        with self.assertRaises(gear_phase.GearPhaseError):
            gear_phase.build_contact_frame(g1, g2)


class ExternalPhaseTests(unittest.TestCase):
    def test_canonical_20_20_pair_rotates_plus_nine_degrees(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20))
        g2 = _pose((40.0, 0.0, 0.0), _params(teeth=20))
        result = gear_phase.compute_phase(g1, g2, "reference", "right")
        self.assertAlmostEqual(math.degrees(result.rotation_rad), 9.0, places=6)
        self.assertEqual(result.translation, (0.0, 0.0, 0.0))

    def test_left_and_right_differ_when_backlash_is_present(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20, backlash=0.2))
        g2 = _pose((40.0, 0.0, 0.0), _params(teeth=20, backlash=0.2))
        right = gear_phase.compute_phase(g1, g2, "keep", "right")
        left = gear_phase.compute_phase(g1, g2, "keep", "left")
        self.assertNotAlmostEqual(right.rotation_rad, left.rotation_rad, places=6)

    def test_zero_backlash_left_and_right_match(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20))
        g2 = _pose((40.0, 0.0, 0.0), _params(teeth=20))
        right = gear_phase.compute_phase(g1, g2, "keep", "right")
        left = gear_phase.compute_phase(g1, g2, "keep", "left")
        self.assertAlmostEqual(right.rotation_rad, left.rotation_rad, places=6)

    def test_smallest_rotation_is_chosen(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20))
        g2 = _pose((40.0, 0.0, 0.0), _params(teeth=20))
        result = gear_phase.compute_phase(g1, g2, "keep", "right")
        self.assertLessEqual(abs(result.rotation_rad), math.pi / 20.0 + 1e-9)

    def test_refuses_axes_too_far_apart(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20))
        g2 = _pose((80.0, 0.0, 0.0), _params(teeth=20))
        with self.assertRaises(gear_phase.GearPhaseError):
            gear_phase.compute_phase(g1, g2, "keep", "right")

    def test_refuses_center_distance_that_cannot_form_working_pressure_angle(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20))
        g2 = _pose((20.0, 0.0, 0.0), _params(teeth=20))
        with self.assertRaises(gear_phase.GearPhaseError):
            gear_phase.compute_phase(g1, g2, "keep", "right")

    def test_refuses_slightly_tight_external_keep_current(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20))
        g2 = _pose((39.9, 0.0, 0.0), _params(teeth=20))
        with self.assertRaises(gear_phase.GearPhaseError):
            gear_phase.compute_phase(g1, g2, "keep", "right")

    def test_keep_current_allows_tight_pair_when_backlash_clears(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20, backlash=0.4))
        g2 = _pose((39.9, 0.0, 0.0), _params(teeth=20, backlash=0.4))
        result = gear_phase.compute_phase(g1, g2, "keep", "right")
        self.assertTrue(math.isfinite(result.rotation_rad))

    def test_operating_mode_moves_second_gear_along_line_of_centers(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20, profile_shift=0.2))
        g2 = _pose((40.0, 0.0, 0.0), _params(teeth=30, profile_shift=0.1))
        result = gear_phase.compute_phase(g1, g2, "operating", "right")
        expected = gear_phase.operating_center_distance(g1, g2)
        self.assertAlmostEqual(result.center_distance, expected)
        self.assertAlmostEqual(result.translation[0], expected - 40.0)
        self.assertAlmostEqual(result.translation[1], 0.0)
        self.assertAlmostEqual(result.translation[2], 0.0)


class HelicalPhaseTests(unittest.TestCase):
    def test_opposite_hand_helical_pair_can_be_phased(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20, helix_angle_deg=15.0))
        g2 = _pose((0.0, 0.0, 0.0), _params(teeth=20, helix_angle_deg=-15.0))
        distance = gear_phase.reference_center_distance(g1, g2)
        g2 = _pose((distance, 0.0, 0.0), _params(teeth=20, helix_angle_deg=-15.0))
        result = gear_phase.compute_phase(g1, g2, "keep", "right")
        self.assertTrue(math.isfinite(result.rotation_rad))

    def test_reversed_second_axis_still_phases(self):
        g1 = _pose((0.0, 0.0, 0.0), _params(teeth=20))
        g2 = _pose(
            (40.0, 0.0, 10.0),
            _params(teeth=20),
            axis=(0.0, 0.0, -1.0),
            x_axis=(1.0, 0.0, 0.0),
        )
        result = gear_phase.compute_phase(g1, g2, "keep", "right")
        self.assertTrue(math.isfinite(result.rotation_rad))


class InternalPhaseTests(unittest.TestCase):
    def _pinion_and_ring(self):
        pinion = _pose((0.0, 0.0, 0.0), _params(teeth=20))
        ring = _pose((20.0, 0.0, 0.0), _params(teeth=40, internal=True, outer_diameter=96.0))
        return pinion, ring

    def test_identity_internal_pair_rotates_ring_plus_4_5_degrees(self):
        pinion, ring = self._pinion_and_ring()
        result = gear_phase.compute_phase(pinion, ring, "reference", "right")
        self.assertAlmostEqual(math.degrees(result.rotation_rad), 4.5, places=6)

    def test_internal_left_and_right_differ_with_backlash(self):
        pinion = _pose((0.0, 0.0, 0.0), _params(teeth=20, backlash=0.2))
        ring = _pose(
            (20.0, 0.0, 0.0),
            _params(teeth=40, internal=True, outer_diameter=96.0, backlash=0.2),
        )
        right = gear_phase.compute_phase(pinion, ring, "keep", "right")
        left = gear_phase.compute_phase(pinion, ring, "keep", "left")
        self.assertNotAlmostEqual(right.rotation_rad, left.rotation_rad, places=6)

    def test_ring_may_be_selected_first(self):
        ring = _pose((0.0, 0.0, 0.0), _params(teeth=40, internal=True, outer_diameter=96.0))
        pinion = _pose((20.0, 0.0, 0.0), _params(teeth=20))
        result = gear_phase.compute_phase(ring, pinion, "reference", "right")
        self.assertTrue(math.isfinite(result.rotation_rad))

    def test_refuses_slightly_loose_internal_keep_current(self):
        pinion = _pose((0.0, 0.0, 0.0), _params(teeth=20))
        ring = _pose((21.0, 0.0, 0.0), _params(teeth=40, internal=True, outer_diameter=96.0))
        with self.assertRaises(gear_phase.GearPhaseError):
            gear_phase.compute_phase(pinion, ring, "keep", "right")


if __name__ == "__main__":
    unittest.main()
