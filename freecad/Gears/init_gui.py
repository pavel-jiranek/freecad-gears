"""Register the Gears workbench."""

import os

import FreeCADGui

_ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "icons", "gears.svg")


class GearsWorkbench(FreeCADGui.Workbench):
    MenuText = "Gears"
    ToolTip = "Create parametric cylindrical spur and helical gears"
    Icon = _ICON

    def Initialize(self):
        from . import commands  # noqa: F401

        command_list = ["Gears_CreateCylindricalGear", "Gears_EditCylindricalGear", "Gears_PhaseGears"]
        self.appendToolbar("Gears", command_list)
        self.appendMenu("Gears", command_list)

    def Activated(self):
        return

    def Deactivated(self):
        return

    def GetClassName(self):
        return "Gui::PythonWorkbench"


FreeCADGui.addWorkbench(GearsWorkbench())
