"""Parametric PartDesign cylindrical gear feature."""

from __future__ import annotations

import math
import os

import FreeCAD

from .gear_math import GearParameterError, GearParameters, compute_geometry
from .solid import GearSolidError, build_gear_shape

_ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "icons", "gears.svg")


def params_from_feature(obj) -> GearParameters:
    return GearParameters(
        normal_module=float(obj.NormalModule),
        teeth=int(obj.Teeth),
        normal_pressure_angle_deg=float(obj.NormalPressureAngle),
        helix_angle_deg=float(obj.HelixAngle),
        face_width=float(obj.FaceWidth),
        internal=bool(obj.Internal),
        profile_shift=float(obj.ProfileShift),
        bore_diameter=float(obj.BoreDiameter),
        outer_diameter=float(obj.OuterDiameter),
        addendum_coefficient=float(obj.AddendumCoefficient),
        dedendum_coefficient=float(obj.DedendumCoefficient),
        root_fillet_coefficient=float(obj.RootFilletCoefficient),
        backlash=float(obj.Backlash),
        involute_points=int(obj.InvolutePoints),
    )


def apply_params_to_feature(obj, params: GearParameters) -> None:
    obj.NormalModule = params.normal_module
    obj.Teeth = params.teeth
    obj.NormalPressureAngle = params.normal_pressure_angle_deg
    obj.HelixAngle = params.helix_angle_deg
    obj.FaceWidth = params.face_width
    obj.Internal = params.internal
    obj.ProfileShift = params.profile_shift
    obj.BoreDiameter = params.bore_diameter
    obj.OuterDiameter = params.outer_diameter
    obj.AddendumCoefficient = params.addendum_coefficient
    obj.DedendumCoefficient = params.dedendum_coefficient
    obj.RootFilletCoefficient = params.root_fillet_coefficient
    obj.Backlash = params.backlash
    obj.InvolutePoints = params.involute_points


class CylindricalGear:
    def __init__(self, obj):
        self._adding_properties = True
        self._ensure_properties(obj)
        obj.Proxy = self
        self._adding_properties = False

    def _ensure_properties(self, obj):
        self._add(obj, "App::PropertyLength", "NormalModule", "Gear", "Normal module", 2.0)
        self._add(obj, "App::PropertyInteger", "Teeth", "Gear", "Number of teeth", 20)
        self._add(obj, "App::PropertyAngle", "NormalPressureAngle", "Gear", "Normal pressure angle", 20.0)
        self._add(
            obj,
            "App::PropertyAngle",
            "HelixAngle",
            "Gear",
            "Helix angle at the reference cylinder; positive is right-hand",
            0.0,
        )
        self._add(obj, "App::PropertyLength", "FaceWidth", "Gear", "Face width", 10.0)
        self._add(obj, "App::PropertyBool", "Internal", "Gear", "Internal gear", False)
        self._add(obj, "App::PropertyFloat", "ProfileShift", "Gear", "Profile shift coefficient", 0.0)
        self._add(obj, "App::PropertyLength", "BoreDiameter", "Gear", "Bore diameter for an external gear", 0.0)
        self._add(obj, "App::PropertyLength", "OuterDiameter", "Gear", "Outer diameter for an internal gear", 0.0)
        self._add(obj, "App::PropertyFloat", "AddendumCoefficient", "Advanced", "Addendum coefficient", 1.0)
        self._add(obj, "App::PropertyFloat", "DedendumCoefficient", "Advanced", "Dedendum coefficient", 1.25)
        self._add(obj, "App::PropertyFloat", "RootFilletCoefficient", "Advanced", "Root fillet coefficient", 0.38)
        self._add(obj, "App::PropertyLength", "Backlash", "Advanced", "Normal backlash / tooth thinning", 0.0)
        self._add(obj, "App::PropertyInteger", "InvolutePoints", "Advanced", "Involute sample count per flank", 16)

        self._add(obj, "App::PropertyLength", "TransverseModule", "Computed", "Transverse module", 0.0, readonly=True)
        self._add(obj, "App::PropertyLength", "ReferenceDiameter", "Computed", "Reference diameter", 0.0, readonly=True)
        self._add(obj, "App::PropertyLength", "TipDiameter", "Computed", "Tip diameter", 0.0, readonly=True)
        self._add(obj, "App::PropertyLength", "RootDiameter", "Computed", "Root diameter", 0.0, readonly=True)
        self._add(obj, "App::PropertyLength", "BaseDiameter", "Computed", "Base diameter", 0.0, readonly=True)
        self._add(obj, "App::PropertyLength", "ToothThickness", "Computed", "Normal tooth thickness", 0.0, readonly=True)

        if hasattr(obj, "addExtension") and "Part::AttachExtensionPython" not in getattr(obj, "Extensions", []):
            try:
                obj.addExtension("Part::AttachExtensionPython")
            except Exception:
                pass

    def _add(self, obj, type_name, name, group, doc, default, readonly=False):
        if not hasattr(obj, name):
            obj.addProperty(type_name, name, group, doc)
            setattr(obj, name, default)
        if readonly:
            obj.setEditorMode(name, 1)

    def execute(self, obj):
        try:
            params = params_from_feature(obj)
            geom = compute_geometry(params)
            shape = build_gear_shape(geom)
        except (GearParameterError, GearSolidError) as exc:
            FreeCAD.Console.PrintError(f"Gear recompute failed: {exc}\n")
            raise

        if hasattr(obj, "positionBySupport"):
            try:
                obj.positionBySupport()
            except Exception:
                pass
        shape.Placement = obj.Placement

        if hasattr(obj, "BaseFeature") and obj.BaseFeature is not None:
            fused = obj.BaseFeature.Shape.fuse(shape)
            fused.transformShape(obj.Placement.inverse().toMatrix(), True)
            obj.Shape = fused
        else:
            obj.Shape = shape

        obj.TransverseModule = geom.transverse_module
        obj.ReferenceDiameter = geom.reference_diameter
        obj.TipDiameter = geom.tip_diameter
        obj.RootDiameter = geom.root_diameter
        obj.BaseDiameter = geom.base_diameter
        obj.ToothThickness = geom.normal_tooth_thickness
        for warning in geom.warnings:
            FreeCAD.Console.PrintWarning(f"Gear: {warning}\n")

    def onChanged(self, obj, prop):
        return

    def dumps(self):
        return None

    def loads(self, state):
        return None

    def onDocumentRestored(self, obj):
        self._adding_properties = True
        self._ensure_properties(obj)
        obj.Proxy = self
        self._adding_properties = False


class ViewProviderCylindricalGear:
    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, vobj):
        self.vobj = vobj

    def getIcon(self):
        return _ICON

    def claimChildren(self):
        return []

    def dumps(self):
        return None

    def loads(self, state):
        return None

    def onDelete(self, vobj, subelements):
        return True

    def setEdit(self, vobj, mode=0):
        if mode != 0:
            return False

        import FreeCADGui

        from .task_panel import GearTaskPanel, show_task_panel

        panel = GearTaskPanel(
            params=params_from_feature(vobj.Object),
            feature=vobj.Object,
            edit_mode=True,
        )
        self.task_panel = panel
        show_task_panel(panel)
        return True

    def unsetEdit(self, vobj, mode=0):
        import FreeCADGui

        FreeCADGui.Control.closeDialog()
        self.task_panel = None
        return True

    def doubleClicked(self, vobj):
        import FreeCADGui

        gui_doc = FreeCADGui.getDocument(vobj.Object.Document.Name)
        if gui_doc is None:
            return False
        gui_doc.setEdit(vobj.Object.Name)
        return True


def _body_name(params: GearParameters) -> str:
    kind = "Internal" if params.internal else "External"
    tooth = "Helical" if abs(params.helix_angle_deg) > 1e-9 else "Spur"
    return f"{kind}{tooth}Gear_z{params.teeth}"


def create_gear_body(doc, params: GearParameters):
    compute_geometry(params)
    body = doc.addObject("PartDesign::Body", _body_name(params))
    feature = doc.addObject("PartDesign::FeaturePython", "CylindricalGear")
    CylindricalGear(feature)
    apply_params_to_feature(feature, params)
    body.addObject(feature)
    if FreeCAD.GuiUp and feature.ViewObject is not None:
        ViewProviderCylindricalGear(feature.ViewObject)
        if body.ViewObject is not None:
            body.ViewObject.Visibility = True
        feature.ViewObject.Visibility = True
    doc.recompute()
    return body, feature


def _gear_from_object(obj):
    if hasattr(obj, "Proxy") and isinstance(getattr(obj, "Proxy", None), CylindricalGear):
        return obj
    if obj.TypeId == "PartDesign::Body":
        for child in obj.Group:
            if hasattr(child, "Proxy") and isinstance(getattr(child, "Proxy", None), CylindricalGear):
                return child
    parent = obj.getParentGeoFeatureGroup() if hasattr(obj, "getParentGeoFeatureGroup") else None
    if parent and parent.TypeId == "PartDesign::Body":
        for child in parent.Group:
            if hasattr(child, "Proxy") and isinstance(getattr(child, "Proxy", None), CylindricalGear):
                return child
    return None


def _gears_from_objects(objects):
    gears = []
    seen = set()
    for obj in objects:
        feature = _gear_from_object(obj)
        if feature is None or feature.FullName in seen:
            continue
        seen.add(feature.FullName)
        gears.append(feature)
    return gears


def find_selected_gears():
    if not FreeCAD.GuiUp:
        return []
    selection = __import__("FreeCADGui").Selection.getSelection()
    return _gears_from_objects(selection)


def find_selected_gear():
    gears = find_selected_gears()
    return gears[0] if gears else None


def movable_object(feature):
    parent = feature.getParentGeoFeatureGroup() if hasattr(feature, "getParentGeoFeatureGroup") else None
    if parent and parent.TypeId == "PartDesign::Body":
        return parent
    return feature


def pose_from_gear_feature(feature):
    from .gear_math import compute_geometry
    from .gear_phase import pose_from_axes

    placement = feature.getGlobalPlacement() if hasattr(feature, "getGlobalPlacement") else feature.Placement
    origin = placement.Base
    rotation = placement.Rotation
    axis = rotation.multVec(FreeCAD.Vector(0, 0, 1))
    x_axis = rotation.multVec(FreeCAD.Vector(1, 0, 0))
    geom = compute_geometry(params_from_feature(feature))
    return pose_from_axes(
        (origin.x, origin.y, origin.z),
        (axis.x, axis.y, axis.z),
        (x_axis.x, x_axis.y, x_axis.z),
        geom,
    )


def _global_placement(obj):
    if hasattr(obj, "getGlobalPlacement"):
        return FreeCAD.Placement(obj.getGlobalPlacement())
    return FreeCAD.Placement(obj.Placement)


def _set_global_placement(obj, global_placement):
    parent = obj.getParentGeoFeatureGroup() if hasattr(obj, "getParentGeoFeatureGroup") else None
    if parent is None:
        obj.Placement = global_placement
        return
    obj.Placement = _global_placement(parent).inverse().multiply(global_placement)


def apply_phase_result(feature, result):
    target = movable_object(feature)
    feature_global = _global_placement(feature)
    target_global = _global_placement(target)
    translation = FreeCAD.Vector(*result.translation)
    axis = feature_global.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
    center = feature_global.Base + translation
    rotation = FreeCAD.Rotation(axis, math.degrees(result.rotation_rad))
    new_base = target_global.Base + translation
    # rotate about the second gear's own axis through its translated center
    offset = new_base - center
    new_base = center + rotation.multVec(offset)
    new_rotation = rotation.multiply(target_global.Rotation)
    _set_global_placement(target, FreeCAD.Placement(new_base, new_rotation))


def compute_phase_for_features(feature1, feature2, distance_mode, flank):
    from .gear_phase import compute_phase

    pose1 = pose_from_gear_feature(feature1)
    pose2 = pose_from_gear_feature(feature2)
    return compute_phase(pose1, pose2, distance_mode, flank)


def phase_gear_features(feature1, feature2, distance_mode, flank):
    result = compute_phase_for_features(feature1, feature2, distance_mode, flank)
    apply_phase_result(feature2, result)
    feature2.Document.recompute()
    return result
