"""GUI commands registered by the Gears workbench."""

from __future__ import annotations

import os

import FreeCAD
import FreeCADGui

from .feature import find_selected_gear, find_selected_gears
from .phase_panel import show_phase_panel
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


class PhaseGearsCommand:
    def GetResources(self):
        return {
            "MenuText": "Phase gears",
            "ToolTip": "Rotate the second selected gear so the chosen flanks touch",
            "Pixmap": os.path.join(_ICON_DIR, "gears.svg"),
        }

    def IsActive(self):
        return len(find_selected_gears()) == 2

    def Activated(self):
        if len(find_selected_gears()) != 2:
            FreeCAD.Console.PrintError("Select two gear bodies or gear features first.\n")
            return
        show_phase_panel()


FreeCADGui.addCommand("Gears_CreateCylindricalGear", CreateCylindricalGearCommand())
FreeCADGui.addCommand("Gears_EditCylindricalGear", EditCylindricalGearCommand())
FreeCADGui.addCommand("Gears_PhaseGears", PhaseGearsCommand())
