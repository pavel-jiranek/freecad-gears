"""Headless FreeCAD tests for gear phasing."""

from __future__ import annotations

import os
import sys
import unittest

import FreeCAD

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import freecad

_NAMESPACE_DIR = os.path.join(ROOT, "freecad")
if _NAMESPACE_DIR not in list(getattr(freecad, "__path__", [])):
    freecad.__path__.append(_NAMESPACE_DIR)

from freecad.Gears.feature import (
    _gear_from_object,
    _gears_from_objects,
    create_gear_body,
    find_selected_gears,
    phase_gear_features,
)
from freecad.Gears.gear_math import GearParameters
from freecad.Gears.gear_phase import GearPhaseError


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.doc = FreeCAD.newDocument("GearPhaseSelect")

    def tearDown(self):
        FreeCAD.closeDocument(self.doc.Name)

    def test_find_selected_gears_returns_empty_without_gui_selection_in_console(self):
        gears = find_selected_gears()
        self.assertEqual(gears, [])

    def test_gear_from_object_maps_body_and_feature_to_same_gear(self):
        body, feature = create_gear_body(
            self.doc,
            GearParameters(bore_diameter=8.0, face_width=10.0),
        )
        mapped_from_body = _gear_from_object(body)
        mapped_from_feature = _gear_from_object(feature)
        self.assertIsNotNone(mapped_from_body)
        self.assertEqual(mapped_from_body.FullName, feature.FullName)
        self.assertEqual(mapped_from_feature.FullName, feature.FullName)
        self.assertEqual(mapped_from_body.FullName, mapped_from_feature.FullName)


class UniqueGearCollectionTests(unittest.TestCase):
    def setUp(self):
        self.doc_a = FreeCAD.newDocument("GearPhaseDocA")
        self.doc_b = FreeCAD.newDocument("GearPhaseDocB")
        self.body_a, self.feature_a = create_gear_body(
            self.doc_a,
            GearParameters(bore_diameter=8.0, face_width=10.0),
        )
        self.body_b, self.feature_b = create_gear_body(
            self.doc_b,
            GearParameters(bore_diameter=8.0, face_width=10.0),
        )

    def tearDown(self):
        FreeCAD.closeDocument(self.doc_a.Name)
        FreeCAD.closeDocument(self.doc_b.Name)

    def test_gears_in_different_documents_share_name_but_remain_distinct(self):
        self.assertEqual(self.feature_a.Name, "CylindricalGear")
        self.assertEqual(self.feature_b.Name, "CylindricalGear")
        gears = _gears_from_objects([self.feature_a, self.feature_b])
        self.assertEqual(len(gears), 2)
        self.assertEqual(gears[0].FullName, self.feature_a.FullName)
        self.assertEqual(gears[1].FullName, self.feature_b.FullName)

    def test_body_and_its_feature_count_as_one_gear(self):
        gears = _gears_from_objects([self.body_a, self.feature_a])
        self.assertEqual(len(gears), 1)
        self.assertEqual(gears[0].FullName, self.feature_a.FullName)

    def test_collection_keeps_object_order(self):
        gears = _gears_from_objects([self.feature_b, self.body_a, self.feature_a])
        self.assertEqual(
            [gear.FullName for gear in gears],
            [self.feature_b.FullName, self.feature_a.FullName],
        )


class PlacementTests(unittest.TestCase):
    def setUp(self):
        self.doc = FreeCAD.newDocument("GearPhasePlace")

    def tearDown(self):
        FreeCAD.closeDocument(self.doc.Name)

    def _pair(self, distance=40.0):
        body1, feature1 = create_gear_body(self.doc, GearParameters(teeth=20, bore_diameter=0.0))
        body2, feature2 = create_gear_body(self.doc, GearParameters(teeth=20, bore_diameter=0.0))
        body2.Placement.Base = FreeCAD.Vector(distance, 0.0, 0.0)
        self.doc.recompute()
        return body1, feature1, body2, feature2

    def test_first_gear_does_not_move(self):
        body1, feature1, body2, feature2 = self._pair()
        before = FreeCAD.Placement(body1.Placement)
        phase_gear_features(feature1, feature2, "keep", "right")
        self.doc.recompute()
        self.assertEqual(body1.Placement.Base, before.Base)
        self.assertEqual(body1.Placement.Rotation.Q, before.Rotation.Q)

    def test_reversed_order_moves_the_second_argument_and_leaves_the_first_fixed(self):
        body1, feature1, body2, feature2 = self._pair()
        before1 = FreeCAD.Placement(body1.Placement)
        before2 = FreeCAD.Placement(body2.Placement)
        phase_gear_features(feature2, feature1, "keep", "right")
        self.doc.recompute()
        self.assertEqual(body2.Placement.Base, before2.Base)
        self.assertEqual(body2.Placement.Rotation.Q, before2.Rotation.Q)
        self.assertNotEqual(body1.Placement.Rotation.Q, before1.Rotation.Q)
        self.assertLessEqual(body1.Shape.distToShape(body2.Shape)[0], 0.05)

    def test_second_gear_rotates_and_solids_touch(self):
        body1, feature1, body2, feature2 = self._pair()
        phase_gear_features(feature1, feature2, "keep", "right")
        self.doc.recompute()
        self.assertLessEqual(body1.Shape.distToShape(body2.Shape)[0], 0.05)

    def test_reference_mode_sets_center_distance(self):
        body1, feature1, body2, feature2 = self._pair(distance=42.0)
        phase_gear_features(feature1, feature2, "reference", "right")
        self.doc.recompute()
        self.assertAlmostEqual(body2.Placement.Base.x, 40.0, places=6)
        self.assertAlmostEqual(body1.Placement.Base.x, 0.0, places=6)

    def test_refused_pair_leaves_placements_unchanged(self):
        body1, feature1, body2, feature2 = self._pair(distance=80.0)
        before = FreeCAD.Placement(body2.Placement)
        with self.assertRaises(GearPhaseError):
            phase_gear_features(feature1, feature2, "keep", "right")
        self.assertEqual(body2.Placement.Base, before.Base)

    def test_reference_mode_phases_gear_in_translated_rotated_container(self):
        body1, feature1, body2, feature2 = self._pair(distance=42.0)
        container = self.doc.addObject("App::Part", "PhaseContainer")
        container.Placement = FreeCAD.Placement(
            FreeCAD.Vector(10.0, 5.0, 3.0),
            FreeCAD.Rotation(FreeCAD.Vector(0.0, 0.0, 1.0), 90.0),
        )
        container.addObject(body2)
        desired_world = FreeCAD.Placement(FreeCAD.Vector(42.0, 0.0, 0.0), FreeCAD.Rotation())
        body2.Placement = container.getGlobalPlacement().inverse().multiply(desired_world)
        self.doc.recompute()

        body1_before = FreeCAD.Placement(body1.getGlobalPlacement())
        container_before = FreeCAD.Placement(container.Placement)
        phase_gear_features(feature1, feature2, "reference", "right")
        self.doc.recompute()

        world1 = feature1.getGlobalPlacement().Base
        world2 = feature2.getGlobalPlacement().Base
        self.assertAlmostEqual((world2 - world1).Length, 40.0, places=6)
        shape1 = body1.Shape.copy()
        shape1.Placement = body1.getGlobalPlacement()
        shape2 = body2.Shape.copy()
        shape2.Placement = body2.getGlobalPlacement()
        self.assertLessEqual(shape1.distToShape(shape2)[0], 0.05)
        self.assertEqual(body1.getGlobalPlacement().Base, body1_before.Base)
        self.assertEqual(body1.getGlobalPlacement().Rotation.Q, body1_before.Rotation.Q)
        self.assertEqual(container.Placement.Base, container_before.Base)
        self.assertEqual(container.Placement.Rotation.Q, container_before.Rotation.Q)


suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
result = unittest.TextTestRunner(verbosity=2, stream=sys.stdout).run(suite)
if not result.wasSuccessful():
    raise SystemExit(1)
