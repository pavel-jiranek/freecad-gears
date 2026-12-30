"""GUI initialization for the Gears addon (FreeCAD 1.1 loader)."""

import os
import sys

import FreeCAD


def _addon_root():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:
        pass
    for path in sys.path:
        if os.path.isfile(os.path.join(path, "package.xml")) and os.path.isdir(
            os.path.join(path, "freecad", "Gears")
        ):
            return path
    return os.path.join(FreeCAD.getUserAppDataDir(), "Mod", "Gears")


_ADDON_ROOT = _addon_root()
if _ADDON_ROOT not in sys.path:
    sys.path.insert(0, _ADDON_ROOT)

import freecad

_NAMESPACE_DIR = os.path.join(_ADDON_ROOT, "freecad")
if _NAMESPACE_DIR not in list(getattr(freecad, "__path__", [])):
    freecad.__path__.append(_NAMESPACE_DIR)

from freecad.Gears import init_gui as _gears_init_gui  # noqa: E402,F401
