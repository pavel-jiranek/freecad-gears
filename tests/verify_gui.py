"""Startup script: verify the Gears workbench loads and can insert a body."""

import FreeCAD
import FreeCADGui


def _shutdown():
    try:
        if FreeCADGui.Control.activeDialog():
            FreeCADGui.Control.closeDialog()
    except Exception:
        pass
    for name in list(FreeCAD.listDocuments()):
        FreeCAD.closeDocument(name)
    FreeCADGui.getMainWindow().close()


def _verify():
    FreeCAD.Console.PrintMessage("GUI verify: start\n")

    workbenches = FreeCADGui.listWorkbenches()
    names = list(workbenches.keys()) if isinstance(workbenches, dict) else list(workbenches)
    FreeCAD.Console.PrintMessage("GUI verify: workbenches = %s\n" % names)
    if "GearsWorkbench" not in names and "Gears" not in names:
        # Some builds key by class name, others by menu text.
        matched = [name for name in names if "Gear" in str(name)]
        if not matched:
            raise RuntimeError("Gears workbench was not registered: %s" % names)

    FreeCADGui.activateWorkbench("GearsWorkbench")

    from freecad.Gears.feature import create_gear_body
    from freecad.Gears.gear_math import GearParameters
    from freecad.Gears.task_panel import GearForm, GearTaskPanel, show_create_panel
    from freecad.Gears import commands  # noqa: F401

    form = GearForm(GearParameters(bore_diameter=6.0))
    assert form.module.value() == 2.0
    assert form.teeth.value() == 20
    assert form.windowTitle() == "Create cylindrical gear"
    form.close()

    panel = GearTaskPanel(GearParameters(bore_diameter=6.0), edit_mode=False)
    assert panel.form.module.value() == 2.0
    assert panel.form.teeth.value() == 20
    assert panel.getStandardButtons() != 0

    show_create_panel(GearParameters(bore_diameter=6.0))
    if not FreeCADGui.Control.activeDialog():
        raise RuntimeError("Create command did not open a Tasks panel")
    FreeCADGui.Control.closeDialog()

    doc = FreeCAD.newDocument("GuiGearVerify")
    body, feature = create_gear_body(doc, GearParameters(bore_diameter=6.0, face_width=8.0))
    doc.recompute()
    if len(body.Shape.Solids) != 1:
        raise RuntimeError("GUI-created gear is not a single solid")

    create_panel = GearTaskPanel(GearParameters(bore_diameter=6.0, face_width=8.0), edit_mode=False)
    if not create_panel.accept():
        raise RuntimeError("Create Tasks panel accept() failed")
    created = [obj for obj in doc.Objects if obj.TypeId == "PartDesign::Body"]
    if len(created) < 2:
        raise RuntimeError("Create Tasks panel did not insert a gear body")

    gui_doc = FreeCADGui.getDocument(doc.Name)
    gui_doc.setEdit(feature.Name)
    if not FreeCADGui.Control.activeDialog():
        raise RuntimeError("Editing the gear feature did not open a Tasks panel")
    edit_panel = feature.ViewObject.Proxy.task_panel
    edit_panel.form.face_width.setValue(12.0)
    if not edit_panel.accept():
        raise RuntimeError("Edit Tasks panel accept() failed")
    doc.recompute()
    if abs(float(feature.FaceWidth) - 12.0) > 1e-9:
        raise RuntimeError("Edit Tasks panel did not update FaceWidth")
    if FreeCADGui.Control.activeDialog():
        raise RuntimeError("Edit Tasks panel stayed open after OK")

    feature.ViewObject.Proxy.doubleClicked(feature.ViewObject)
    if not FreeCADGui.Control.activeDialog():
        raise RuntimeError("Double-click did not open a Tasks panel")
    feature.ViewObject.Proxy.task_panel.reject()
    if FreeCADGui.Control.activeDialog():
        raise RuntimeError("Cancel did not close the Tasks panel")

    create_cmd = FreeCADGui.listCommands()
    if "Gears_CreateCylindricalGear" not in create_cmd:
        raise RuntimeError("Create command was not registered")
    if "Gears_EditCylindricalGear" not in create_cmd:
        raise RuntimeError("Edit command was not registered")

    if "Gears_PhaseGears" not in create_cmd:
        raise RuntimeError("Phase command was not registered")

    from PySide import QtWidgets

    from freecad.Gears.phase_panel import PhaseForm, PhaseTaskPanel
    from freecad.Gears.task_panel import show_task_panel
    import freecad.Gears.phase_panel as phase_panel

    form = PhaseForm()
    assert form.distance_mode.currentText() == "Keep current"
    assert form.flank.currentText() == "Right flank"
    if form.findChildren(QtWidgets.QRadioButton):
        raise RuntimeError("Phase form without a selection should not list gear radios")
    form.close()
    panel = PhaseTaskPanel()
    assert panel.getStandardButtons() != 0

    warnings = []
    errors = []
    original_warning = QtWidgets.QMessageBox.warning
    original_print_error = FreeCAD.Console.PrintError

    def _capture_warning(*args, **kwargs):
        warnings.append(args[2] if len(args) > 2 else kwargs.get("text", ""))
        return QtWidgets.QMessageBox.Ok

    def _capture_error(message):
        errors.append(str(message))
        original_print_error(message)

    QtWidgets.QMessageBox.warning = _capture_warning
    FreeCAD.Console.PrintError = _capture_error
    try:
        body2, feature2 = create_gear_body(
            doc, GearParameters(bore_diameter=6.0, face_width=8.0)
        )
        body.Placement.Base = FreeCAD.Vector(0.0, 0.0, 0.0)
        body2.Placement.Base = FreeCAD.Vector(80.0, 0.0, 0.0)
        doc.recompute()
        before1 = FreeCAD.Placement(body.Placement)
        before2 = FreeCAD.Placement(body2.Placement)

        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(doc.Name, body.Name)
        FreeCADGui.Selection.addSelection(doc.Name, body2.Name)

        live = PhaseTaskPanel()
        show_task_panel(live)
        radios = live.form.findChildren(QtWidgets.QRadioButton)
        if len(radios) != 2:
            raise RuntimeError("Phase panel should offer one radio per selected gear body")
        if radios[0].text() != body.Label or radios[1].text() != body2.Label:
            raise RuntimeError(
                "Phase panel radios should use gear body labels: %s"
                % [radio.text() for radio in radios]
            )
        if radios[0].isChecked() or not radios[1].isChecked():
            raise RuntimeError("Phase panel should default to moving the second selected gear")
        if live.accept():
            raise RuntimeError("Failed phase OK should keep the panel open")
        if not FreeCADGui.Control.activeDialog():
            raise RuntimeError("Failed phase OK closed the Tasks panel")
        if body.Placement.Base != before1.Base or body2.Placement.Base != before2.Base:
            raise RuntimeError("Failed phase OK moved a gear")
        if live.accept():
            raise RuntimeError("Retry after failed phase OK should still fail")

        body2.Placement.Base = FreeCAD.Vector(40.0, 0.0, 0.0)
        doc.recompute()
        undo_names = list(getattr(doc, "UndoNames", []))
        if getattr(doc, "HasPendingTransaction", False) and undo_names and undo_names[-1] == "Phase gears":
            raise RuntimeError("Failed phase OK left a leftover Phase gears transaction")
        if undo_names.count("Phase gears"):
            raise RuntimeError("Failed phase OK accumulated a Phase gears undo record")

        if not live.accept():
            raise RuntimeError("Phase OK failed after the pair was made meshable")
        if FreeCADGui.Control.activeDialog():
            raise RuntimeError("Successful phase OK left the Tasks panel open")
        undo_names = list(getattr(doc, "UndoNames", []))
        if undo_names.count("Phase gears") != 1:
            raise RuntimeError(
                "Retry after failure accumulated Phase gears undo records: %s" % undo_names
            )
        if getattr(doc, "HasPendingTransaction", False):
            raise RuntimeError("Successful phase OK left a pending transaction")

        body.Placement = before1
        body2.Placement = before2
        body2.Placement.Base = FreeCAD.Vector(40.0, 0.0, 0.0)
        doc.recompute()
        before1 = FreeCAD.Placement(body.Placement)
        before2 = FreeCAD.Placement(body2.Placement)
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(doc.Name, body.Name)
        FreeCADGui.Selection.addSelection(doc.Name, body2.Name)
        live = PhaseTaskPanel()
        show_task_panel(live)
        radios = live.form.findChildren(QtWidgets.QRadioButton)
        if len(radios) != 2:
            raise RuntimeError("Phase panel lost the gear-to-move radios")
        radios[0].setChecked(True)
        if not live.accept():
            raise RuntimeError("Phase OK failed when moving the first selected gear")
        if FreeCADGui.Control.activeDialog():
            raise RuntimeError("Successful first-gear phase OK left the Tasks panel open")
        if body2.Placement.Base != before2.Base or body2.Placement.Rotation.Q != before2.Rotation.Q:
            raise RuntimeError("Moving the first gear also moved the second gear")
        if body.Placement.Rotation.Q == before1.Rotation.Q:
            raise RuntimeError("Moving the first gear did not rotate it")

        saved_label1 = body.Label
        saved_label2 = body2.Label
        label_prefs = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Document")
        saved_duplicate_labels = label_prefs.GetBool("DuplicateLabels", False)
        label_prefs.SetBool("DuplicateLabels", True)
        try:
            body.Label = "SameGear"
            body2.Label = "SameGear"
            FreeCADGui.Selection.clearSelection()
            FreeCADGui.Selection.addSelection(doc.Name, body.Name)
            FreeCADGui.Selection.addSelection(doc.Name, body2.Name)
            labeled = PhaseTaskPanel()
            radios = labeled.form.findChildren(QtWidgets.QRadioButton)
            expected = ["SameGear (%s)" % body.Name, "SameGear (%s)" % body2.Name]
            if [radio.text() for radio in radios] != expected:
                raise RuntimeError(
                    "Duplicate body labels should be disambiguated with the body name: %s"
                    % [radio.text() for radio in radios]
                )
            labeled.form.close()
        finally:
            body.Label = saved_label1
            body2.Label = saved_label2
            label_prefs.SetBool("DuplicateLabels", saved_duplicate_labels)

        body.Placement = before1
        body2.Placement = before2
        feature2.Teeth = 1
        doc.recompute()
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(doc.Name, body.Name)
        FreeCADGui.Selection.addSelection(doc.Name, body2.Name)
        live = PhaseTaskPanel()
        show_task_panel(live)
        try:
            accepted = live.accept()
        except Exception as exc:
            raise RuntimeError("Phase OK let %s escape: %s" % (type(exc).__name__, exc))
        if accepted:
            raise RuntimeError("Invalid gear parameters should keep the panel open")
        if not FreeCADGui.Control.activeDialog():
            raise RuntimeError("Invalid gear parameters closed the Tasks panel")
        if body.Placement.Base != before1.Base:
            raise RuntimeError("Invalid gear parameters moved the first gear")
        live.reject()
        feature2.Teeth = 20
        doc.recompute()

        body2.Placement.Base = FreeCAD.Vector(40.0, 0.0, 0.0)
        doc.recompute()
        before2 = FreeCAD.Placement(body2.Placement)
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(doc.Name, body.Name)
        FreeCADGui.Selection.addSelection(doc.Name, body2.Name)

        def _boom(*args, **kwargs):
            raise RuntimeError("placement boom")

        original_apply = phase_panel.apply_phase_result
        phase_panel.apply_phase_result = _boom
        live = PhaseTaskPanel()
        show_task_panel(live)
        try:
            try:
                accepted = live.accept()
            except Exception as exc:
                raise RuntimeError("Phase OK let placement error escape: %s" % exc)
            if accepted:
                raise RuntimeError("Placement failure should keep the panel open")
            if not FreeCADGui.Control.activeDialog():
                raise RuntimeError("Placement failure closed the Tasks panel")
            if body.Placement.Base != before1.Base or body2.Placement.Base != before2.Base:
                raise RuntimeError("Placement failure moved a gear")
            if getattr(doc, "HasPendingTransaction", False):
                raise RuntimeError("Placement failure left a pending Phase gears transaction")
            body2.Placement.Base = FreeCAD.Vector(41.0, 0.0, 0.0)
            undo_names = list(getattr(doc, "UndoNames", []))
            if getattr(doc, "HasPendingTransaction", False) and undo_names and undo_names[-1] == "Phase gears":
                raise RuntimeError("Placement failure left a leftover Phase gears transaction")
        finally:
            phase_panel.apply_phase_result = original_apply
            live.reject()

        FreeCADGui.Selection.clearSelection()
        live = PhaseTaskPanel()
        show_task_panel(live)
        errors.clear()
        warnings.clear()
        if live.accept():
            raise RuntimeError("Phase OK without two gears should fail")
        if not FreeCADGui.Control.activeDialog():
            raise RuntimeError("Phase OK without two gears closed the Tasks panel")
        if not any("two gears" in message.lower() for message in warnings):
            raise RuntimeError("Phase OK without two gears did not show a dialog")
        if not any("two gears" in message.lower() for message in errors):
            raise RuntimeError("Phase OK without two gears did not print a console error")
        live.reject()
    finally:
        QtWidgets.QMessageBox.warning = original_warning
        FreeCAD.Console.PrintError = original_print_error

    FreeCAD.Console.PrintMessage("GUI verify: OK\n")


try:
    _verify()
except Exception as exc:
    FreeCAD.Console.PrintError("GUI verify failed: %s\n" % exc)
    raise
finally:
    _shutdown()
