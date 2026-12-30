"""Tasks panel for cylindrical gear parameters."""

from __future__ import annotations

import FreeCAD
import FreeCADGui
from PySide import QtWidgets

from .feature import apply_params_to_feature, create_gear_body
from .gear_math import GearParameterError, GearParameters, compute_geometry

_ACTIVE_PANEL = None


class GearForm(QtWidgets.QWidget):
    def __init__(self, params: GearParameters | None = None, parent=None, edit_mode: bool = False):
        super().__init__(parent)
        self.setWindowTitle("Edit cylindrical gear" if edit_mode else "Create cylindrical gear")
        self._params = params or GearParameters()
        self._build_ui()
        self._load(self._params)
        self._sync_internal_fields()

    def parameters(self) -> GearParameters:
        return GearParameters(
            normal_module=self.module.value(),
            teeth=self.teeth.value(),
            normal_pressure_angle_deg=self.pressure_angle.value(),
            helix_angle_deg=self.helix_angle.value(),
            face_width=self.face_width.value(),
            internal=self.kind.currentIndex() == 1,
            profile_shift=self.profile_shift.value(),
            bore_diameter=self.bore.value(),
            outer_diameter=self.outer.value(),
            addendum_coefficient=self.addendum.value(),
            dedendum_coefficient=self.dedendum.value(),
            root_fillet_coefficient=self.fillet.value(),
            backlash=self.backlash.value(),
            involute_points=self.involute_points.value(),
        )

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()

        self.module = self._length(0.1, 100.0, 0.1, " mm")
        self.teeth = QtWidgets.QSpinBox()
        self.teeth.setRange(5, 400)
        self.pressure_angle = self._angle(5.0, 35.0, 0.5)
        self.helix_angle = self._angle(-44.9, 44.9, 0.5)
        self.face_width = self._length(0.1, 500.0, 0.5, " mm")
        self.kind = QtWidgets.QComboBox()
        self.kind.addItems(["External", "Internal"])
        self.profile_shift = QtWidgets.QDoubleSpinBox()
        self.profile_shift.setRange(-1.5, 1.5)
        self.profile_shift.setSingleStep(0.05)
        self.profile_shift.setDecimals(3)
        self.bore = self._length(0.0, 1000.0, 0.5, " mm")
        self.outer = self._length(0.0, 2000.0, 0.5, " mm")

        form.addRow("Normal module", self.module)
        form.addRow("Number of teeth", self.teeth)
        form.addRow("Normal pressure angle", self.pressure_angle)
        form.addRow("Helix angle", self.helix_angle)
        form.addRow("Face width", self.face_width)
        form.addRow("Gear type", self.kind)
        form.addRow("Profile shift coefficient", self.profile_shift)
        form.addRow("Bore diameter", self.bore)
        form.addRow("Outer diameter", self.outer)
        layout.addLayout(form)

        advanced = QtWidgets.QGroupBox("Advanced")
        advanced.setCheckable(True)
        advanced.setChecked(False)
        adv = QtWidgets.QFormLayout(advanced)
        self.addendum = self._factor(0.1, 2.0, 1.0)
        self.dedendum = self._factor(0.2, 2.5, 1.25)
        self.fillet = self._factor(0.0, 1.0, 0.38)
        self.backlash = self._length(0.0, 10.0, 0.01, " mm")
        self.involute_points = QtWidgets.QSpinBox()
        self.involute_points.setRange(4, 64)
        adv.addRow("Addendum coefficient", self.addendum)
        adv.addRow("Dedendum coefficient", self.dedendum)
        adv.addRow("Root fillet coefficient", self.fillet)
        adv.addRow("Backlash", self.backlash)
        adv.addRow("Involute sample count", self.involute_points)
        layout.addWidget(advanced)

        hint = QtWidgets.QLabel(
            "Helix angle 0° creates a spur gear. Positive helix angle is right-hand."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.kind.currentIndexChanged.connect(self._sync_internal_fields)
        self.module.valueChanged.connect(self._maybe_fill_outer)
        self.teeth.valueChanged.connect(self._maybe_fill_outer)
        self.helix_angle.valueChanged.connect(self._maybe_fill_outer)

    def _load(self, params: GearParameters):
        self.module.setValue(params.normal_module)
        self.teeth.setValue(params.teeth)
        self.pressure_angle.setValue(params.normal_pressure_angle_deg)
        self.helix_angle.setValue(params.helix_angle_deg)
        self.face_width.setValue(params.face_width)
        self.kind.setCurrentIndex(1 if params.internal else 0)
        self.profile_shift.setValue(params.profile_shift)
        self.bore.setValue(params.bore_diameter)
        self.outer.setValue(params.outer_diameter)
        self.addendum.setValue(params.addendum_coefficient)
        self.dedendum.setValue(params.dedendum_coefficient)
        self.fillet.setValue(params.root_fillet_coefficient)
        self.backlash.setValue(params.backlash)
        self.involute_points.setValue(params.involute_points)

    def _sync_internal_fields(self):
        internal = self.kind.currentIndex() == 1
        self.bore.setEnabled(not internal)
        self.outer.setEnabled(internal)
        if internal:
            self.teeth.setMinimum(16)
            self._maybe_fill_outer()
        else:
            self.teeth.setMinimum(5)

    def _maybe_fill_outer(self):
        if self.kind.currentIndex() != 1:
            return
        if self.outer.value() > 0.0:
            return
        try:
            preview = self.parameters()
            preview.internal = True
            preview.outer_diameter = 1.0
            geom = compute_geometry(
                GearParameters(
                    normal_module=preview.normal_module,
                    teeth=max(preview.teeth, 16),
                    normal_pressure_angle_deg=preview.normal_pressure_angle_deg,
                    helix_angle_deg=preview.helix_angle_deg,
                    face_width=preview.face_width,
                    internal=True,
                    profile_shift=preview.profile_shift,
                    outer_diameter=10_000.0,
                    addendum_coefficient=preview.addendum_coefficient,
                    dedendum_coefficient=preview.dedendum_coefficient,
                )
            )
            self.outer.setValue(geom.root_diameter + 2.0 * preview.normal_module)
        except GearParameterError:
            self.outer.setValue(50.0)

    @staticmethod
    def _length(minimum, maximum, step, suffix):
        box = QtWidgets.QDoubleSpinBox()
        box.setRange(minimum, maximum)
        box.setSingleStep(step)
        box.setDecimals(3)
        box.setSuffix(suffix)
        return box

    @staticmethod
    def _angle(minimum, maximum, step):
        box = QtWidgets.QDoubleSpinBox()
        box.setRange(minimum, maximum)
        box.setSingleStep(step)
        box.setDecimals(2)
        box.setSuffix(" °")
        return box

    @staticmethod
    def _factor(minimum, maximum, value):
        box = QtWidgets.QDoubleSpinBox()
        box.setRange(minimum, maximum)
        box.setSingleStep(0.05)
        box.setDecimals(3)
        box.setValue(value)
        return box


class GearTaskPanel:
    def __init__(
        self,
        params: GearParameters | None = None,
        feature=None,
        edit_mode: bool = False,
    ):
        self.feature = feature
        self.edit_mode = edit_mode
        self.form = GearForm(params=params, edit_mode=edit_mode)

    def getStandardButtons(self, *args):
        return _ok_cancel_buttons()

    def accept(self):
        try:
            params = self.form.parameters()
            compute_geometry(params)
        except GearParameterError as exc:
            QtWidgets.QMessageBox.warning(self.form, "Invalid gear parameters", str(exc))
            return False

        if self.edit_mode:
            if not self._apply_edit(params):
                return False
        elif not self._create_gear(params):
            return False

        self._close_panel()
        return True

    def reject(self):
        self._close_panel()
        return True

    def _create_gear(self, params: GearParameters) -> bool:
        doc = FreeCAD.ActiveDocument or FreeCAD.newDocument("Gears")
        doc.openTransaction("Create cylindrical gear")
        try:
            body, _feature = create_gear_body(doc, params)
            FreeCADGui.Selection.clearSelection()
            FreeCADGui.Selection.addSelection(doc.Name, body.Name)
            FreeCADGui.SendMsgToActiveView("ViewFit")
            doc.commitTransaction()
        except Exception as exc:  # noqa: BLE001
            doc.abortTransaction()
            FreeCAD.Console.PrintError(f"Could not create gear: {exc}\n")
            return False
        return True

    def _apply_edit(self, params: GearParameters) -> bool:
        feature = self.feature
        if feature is None:
            FreeCAD.Console.PrintError("No gear feature is available to edit.\n")
            return False
        doc = feature.Document
        doc.openTransaction("Edit cylindrical gear")
        try:
            apply_params_to_feature(feature, params)
            doc.recompute()
            doc.commitTransaction()
        except Exception as exc:  # noqa: BLE001
            doc.abortTransaction()
            FreeCAD.Console.PrintError(f"Could not edit gear: {exc}\n")
            return False
        return True

    def _close_panel(self):
        if self.edit_mode:
            gui_doc = FreeCADGui.ActiveDocument
            if gui_doc is not None:
                gui_doc.resetEdit()
                return
        FreeCADGui.Control.closeDialog()


def show_task_panel(panel: GearTaskPanel) -> None:
    global _ACTIVE_PANEL
    if FreeCADGui.Control.activeDialog():
        FreeCADGui.Control.closeDialog()
    _ACTIVE_PANEL = panel
    FreeCADGui.Control.showDialog(panel)


def show_create_panel(params: GearParameters | None = None) -> GearTaskPanel:
    panel = GearTaskPanel(params=params or GearParameters(), edit_mode=False)
    show_task_panel(panel)
    return panel


def _button_flag(button) -> int:
    if button is None:
        return 0
    return int(getattr(button, "value", button))


def _ok_cancel_buttons() -> int:
    box = QtWidgets.QDialogButtonBox
    ok = getattr(box, "Ok", None)
    cancel = getattr(box, "Cancel", None)
    standard = getattr(box, "StandardButton", None)
    if standard is not None:
        ok = getattr(standard, "Ok", ok)
        cancel = getattr(standard, "Cancel", cancel)
    return _button_flag(ok) | _button_flag(cancel)
