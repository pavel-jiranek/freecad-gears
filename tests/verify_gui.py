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

    FreeCAD.Console.PrintMessage("GUI verify: OK\n")


try:
    _verify()
except Exception as exc:
    FreeCAD.Console.PrintError("GUI verify failed: %s\n" % exc)
    raise
finally:
    _shutdown()
