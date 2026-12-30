"""GUI commands registered by the Gears workbench."""

from __future__ import annotations

import os

import FreeCAD
import FreeCADGui

from .feature import find_selected_gear
from .task_panel import show_create_panel

_ICON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "icons")


class CreateCylindricalGearCommand:
    def GetResources(self):
        return {
            "MenuText": "Create cylindrical gear",
            "ToolTip": "Insert a parametric spur or helical gear as a PartDesign Body",
            "Pixmap": os.path.join(_ICON_DIR, "create_gear.svg"),
        }

    def IsActive(self):
        return True

    def Activated(self):
        show_create_panel()


class EditCylindricalGearCommand:
    def GetResources(self):
        return {
            "MenuText": "Edit gear",
            "ToolTip": "Edit the selected cylindrical gear parameters",
            "Pixmap": os.path.join(_ICON_DIR, "edit_gear.svg"),
        }

    def IsActive(self):
        return find_selected_gear() is not None

    def Activated(self):
        feature = find_selected_gear()
        if feature is None:
            FreeCAD.Console.PrintError("Select a gear body or gear feature first.\n")
            return
        gui_doc = FreeCADGui.getDocument(feature.Document.Name)
        if gui_doc is None:
            FreeCAD.Console.PrintError("No GUI document is available for the selected gear.\n")
            return
        if FreeCADGui.Control.activeDialog():
            FreeCADGui.Control.closeDialog()
        gui_doc.setEdit(feature.Name)


FreeCADGui.addCommand("Gears_CreateCylindricalGear", CreateCylindricalGearCommand())
FreeCADGui.addCommand("Gears_EditCylindricalGear", EditCylindricalGearCommand())
