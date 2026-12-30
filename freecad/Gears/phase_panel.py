"""Tasks panel for phasing two selected gears."""

from __future__ import annotations

import FreeCAD
import FreeCADGui
from PySide import QtWidgets

from .feature import (
    apply_phase_result,
    compute_phase_for_features,
    find_selected_gears,
    movable_object,
)
from .task_panel import _ok_cancel_buttons, show_task_panel

_DISTANCE_MODES = {
    "Keep current": "keep",
    "Reference": "reference",
    "Operating": "operating",
}
_FLANKS = {
    "Right flank": "right",
    "Left flank": "left",
}


def _gear_radio_labels(gears):
    bodies = [movable_object(gear) for gear in gears]
    labels = [body.Label for body in bodies]
    if len(set(labels)) != len(labels):
        return ["%s (%s)" % (body.Label, body.Name) for body in bodies]
    return labels


class PhaseForm(QtWidgets.QWidget):
    def __init__(self, gears=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Phase gears")
        layout = QtWidgets.QFormLayout(self)

        self._move_radios = []
        gears = list(gears or [])
        radio_box = QtWidgets.QWidget()
        radio_layout = QtWidgets.QVBoxLayout(radio_box)
        radio_layout.setContentsMargins(0, 0, 0, 0)
        labels = _gear_radio_labels(gears)
        for index, gear in enumerate(gears):
            radio = QtWidgets.QRadioButton(labels[index])
            radio.setProperty("gearFullName", gear.FullName)
            radio_layout.addWidget(radio)
            self._move_radios.append(radio)
        if self._move_radios:
            self._move_radios[-1].setChecked(True)
            layout.addRow("Gear to move", radio_box)
        else:
            radio_box.deleteLater()

        hint = QtWidgets.QLabel(
            "The unselected gear stays fixed. The chosen gear is translated and rotated."
        )
        hint.setWordWrap(True)
        layout.addRow(hint)

        self.distance_mode = QtWidgets.QComboBox()
        self.distance_mode.addItems(list(_DISTANCE_MODES))
        self.flank = QtWidgets.QComboBox()
        self.flank.addItems(list(_FLANKS))
        layout.addRow("Center distance", self.distance_mode)
        layout.addRow("Contact flank", self.flank)

    def moving_gear_fullname(self):
        for radio in self._move_radios:
            if radio.isChecked():
                return radio.property("gearFullName")
        return None


class PhaseTaskPanel:
    def __init__(self):
        self.form = PhaseForm(find_selected_gears())

    def getStandardButtons(self, *args):
        return _ok_cancel_buttons()

    def _fail(self, reason):
        FreeCAD.Console.PrintError(f"{reason}\n")
        QtWidgets.QMessageBox.warning(self.form, "Phase gears", str(reason))
        return False

    def _fixed_and_moving(self, gears):
        moving_name = self.form.moving_gear_fullname()
        if not moving_name:
            return gears[0], gears[1]
        moving = next((gear for gear in gears if gear.FullName == moving_name), None)
        if moving is None:
            raise ValueError("The gear selected to move is no longer selected.")
        fixed = gears[1] if gears[0].FullName == moving.FullName else gears[0]
        return fixed, moving

    def accept(self):
        gears = find_selected_gears()
        if len(gears) != 2:
            return self._fail("Select exactly two gears.")
        try:
            fixed, moving = self._fixed_and_moving(gears)
        except ValueError as exc:
            return self._fail(exc)
        distance_mode = _DISTANCE_MODES[self.form.distance_mode.currentText()]
        flank = _FLANKS[self.form.flank.currentText()]
        try:
            result = compute_phase_for_features(fixed, moving, distance_mode, flank)
        except Exception as exc:  # noqa: BLE001
            return self._fail(exc)

        doc = moving.Document
        try:
            doc.openTransaction("Phase gears")
            apply_phase_result(moving, result)
            doc.recompute()
            doc.commitTransaction()
        except Exception as exc:  # noqa: BLE001
            try:
                doc.abortTransaction()
            except Exception:
                pass
            return self._fail(exc)
        FreeCADGui.Control.closeDialog()
        return True

    def reject(self):
        FreeCADGui.Control.closeDialog()
        return True


def show_phase_panel():
    show_task_panel(PhaseTaskPanel())
