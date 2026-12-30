# FreeCAD Gears

A FreeCAD 1.1 workbench that inserts one parametric PartDesign Body for a cylindrical spur or helical gear, external or internal.

The tooth flanks are involute. Spur gears are helix angle `0`. Positive helix angle is right-hand; negative is left-hand.

![Screenshot](screenshot.png)

## Installation (Flatpak)

FreeCAD 1.1.1 is assumed to be installed as the Flatpak `org.freecad.FreeCAD`.

1. Close FreeCAD.
2. From this repository:

```bash
./scripts/install-flatpak.sh
```

The script creates `~/.var/app/org.freecad.FreeCAD/data/FreeCAD/v1-1/Mod` and links this repository as `Mod/Gears`.

Manual equivalent:

```bash
mkdir -p ~/.var/app/org.freecad.FreeCAD/data/FreeCAD/v1-1/Mod
ln -s /home/pavel/repos/freecad-gears ~/.var/app/org.freecad.FreeCAD/data/FreeCAD/v1-1/Mod/Gears
```

3. Start FreeCAD:

```bash
flatpak run org.freecad.FreeCAD
```

4. If the workbench is missing, confirm the addon path in **View → Panels → Python console**:

```python
import os
print(os.path.join(FreeCAD.getUserAppDataDir(), "Mod"))
```

The workbench folder must contain `package.xml`, `Init.py`, and `InitGui.py`.

## Usage

1. Open FreeCAD and switch to the **Gears** workbench.
2. Run **Create cylindrical gear**. The parameters open in the **Tasks** panel.
3. Enter:
   - normal module
   - number of teeth
   - normal pressure angle
   - helix angle at the reference cylinder
   - face width
   - internal or external
   - profile shift coefficient
   - bore diameter for an external gear (`0` leaves the gear solid)
   - outer diameter for an internal gear
4. Optional **Advanced** values: addendum coefficient (`1.0`), dedendum coefficient (`1.25`), root fillet coefficient (`0.38`), backlash (`0`), and involute sample count (`16`).
5. Click **OK**. A single PartDesign Body appears at the origin, with the gear axis along Z. **Cancel** leaves the document unchanged.
6. To change the gear later, select the gear body or `CylindricalGear` feature and use **Edit gear**, or double-click the `CylindricalGear` feature. The same Tasks panel opens with the current values. You can also edit the feature Data properties.

7. To mesh two gears, place them with parallel axes, select both gears, then run **Phase gears**. The Tasks panel can keep the current center distance or move one gear to the reference or operating center distance, choose which gear body is translated and rotated, and phase on the left or right flank of the moving gear. The other gear stays fixed. The second selected gear is moved by default. Only compatible pairs can be phased: same normal module, same normal pressure angle, matching helix hands, and external-external or internal-external. If involute flank contact is impossible, neither gear moves.

Computed read-only properties include transverse module, reference/tip/root/base diameters, and tooth thickness.

## Development tests

ISO math tests (system Python):

```bash
python3 -m unittest discover -s tests -v
```

Solid generation tests (Flatpak FreeCAD):

```bash
flatpak run --filesystem="$PWD" --command=FreeCADCmd org.freecad.FreeCAD "$PWD/tests/freecad_test_solids.py"
flatpak run --filesystem="$PWD" --command=FreeCADCmd org.freecad.FreeCAD "$PWD/tests/freecad_test_feature.py"
flatpak run --filesystem="$PWD" --command=FreeCADCmd org.freecad.FreeCAD "$PWD/tests/freecad_test_phase.py"
```
