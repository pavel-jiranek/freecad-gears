"""Tasks panel for phasing two selected gears."""

from __future__ import annotations

import FreeCAD
import FreeCADGui
from PySide import QtWidgets

from .feature import apply_phase_result, compute_phase_for_features, find_selected_gears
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


class PhaseForm(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Phase gears")
        layout = QtWidgets.QFormLayout(self)
        self.distance_mode = QtWidgets.QComboBox()
        self.distance_mode.addItems(list(_DISTANCE_MODES))
        self.flank = QtWidgets.QComboBox()
        self.flank.addItems(list(_FLANKS))
        layout.addRow("Center distance", self.distance_mode)
        layout.addRow("Contact flank", self.flank)
        hint = QtWidgets.QLabel(
            "The first selected gear stays fixed. Only the second gear is moved."
        )
        hint.setWordWrap(True)
        layout.addRow(hint)


class PhaseTaskPanel:
    def __init__(self):
        self.form = PhaseForm()

    def getStandardButtons(self, *args):
        return _ok_cancel_buttons()

    def _fail(self, reason):
        FreeCAD.Console.PrintError(f"{reason}\n")
        QtWidgets.QMessageBox.warning(self.form, "Phase gears", str(reason))
        return False

    def accept(self):
        gears = find_selected_gears()
        if len(gears) != 2:
            return self._fail("Select exactly two gears.")
        distance_mode = _DISTANCE_MODES[self.form.distance_mode.currentText()]
        flank = _FLANKS[self.form.flank.currentText()]
        try:
            result = compute_phase_for_features(gears[0], gears[1], distance_mode, flank)
        except Exception as exc:  # noqa: BLE001
            return self._fail(exc)

        doc = gears[1].Document
        try:
            doc.openTransaction("Phase gears")
            apply_phase_result(gears[1], result)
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
