"""Headless tests for the parametric PartDesign gear body."""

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

from freecad.Gears.feature import create_gear_body
from freecad.Gears.gear_math import GearParameters


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.doc = FreeCAD.newDocument("GearFeatureTest")

    def tearDown(self):
        FreeCAD.closeDocument(self.doc.Name)

    def test_creates_single_partdesign_body(self):
        body, feature = create_gear_body(
            self.doc,
            GearParameters(bore_diameter=8.0, face_width=10.0),
        )
        self.doc.recompute()
        self.assertEqual(body.TypeId, "PartDesign::Body")
        self.assertEqual(feature.TypeId, "PartDesign::FeaturePython")
        self.assertEqual(len(body.Group), 1)
        self.assertEqual(len(body.Shape.Solids), 1)
        self.assertAlmostEqual(body.Shape.BoundBox.ZLength, 10.0, places=3)

    def test_property_change_rebuilds_shape(self):
        body, feature = create_gear_body(
            self.doc,
            GearParameters(teeth=20, face_width=8.0, bore_diameter=0.0),
        )
        self.doc.recompute()
        original_volume = body.Shape.Volume
        feature.FaceWidth = 12.0
        self.doc.recompute()
        self.assertAlmostEqual(body.Shape.BoundBox.ZLength, 12.0, places=3)
        self.assertGreater(body.Shape.Volume, original_volume)
        self.assertEqual(len(body.Shape.Solids), 1)

    def test_computed_properties_are_updated(self):
        _body, feature = create_gear_body(self.doc, GearParameters(teeth=20, normal_module=2.0))
        self.doc.recompute()
        self.assertAlmostEqual(float(feature.ReferenceDiameter), 40.0, places=5)
        self.assertAlmostEqual(float(feature.TipDiameter), 44.0, places=5)


suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
result = unittest.TextTestRunner(verbosity=2, stream=sys.stdout).run(suite)
if not result.wasSuccessful():
    raise SystemExit(1)
