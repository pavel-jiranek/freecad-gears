"""Build a single solid from a cylindrical gear transverse profile."""

from __future__ import annotations

import math

import FreeCAD
import Part

from .gear_math import GearGeometry
from .profile import transverse_profile_points


class GearSolidError(RuntimeError):
    """Raised when the gear solid cannot be built."""


def build_gear_shape(geom: GearGeometry):
    points = transverse_profile_points(geom)
    if len(points) < 8:
        raise GearSolidError("Tooth profile has too few points.")

    if abs(geom.helix_angle_rad) < 1e-12:
        solid = _extrude_profile(points, geom)
    else:
        solid = _loft_helical(points, geom)

    if geom.parameters.internal:
        solid = _make_internal_ring(solid, geom)
    elif geom.parameters.bore_diameter > 0.0:
        solid = _cut_bore(solid, geom)

    solid = _single_solid(solid)
    if solid.Volume <= 0.0:
        raise GearSolidError("Generated gear has no volume.")
    return solid


def _wire_from_points(points, z=0.0):
    vectors = [FreeCAD.Vector(x, y, z) for x, y in points]
    if vectors[0].distanceToPoint(vectors[-1]) > 1e-9:
        vectors.append(vectors[0])
    wire = Part.makePolygon(vectors)
    if not wire.isClosed():
        raise GearSolidError("Gear profile wire is not closed.")
    return wire


def _face_from_points(points, z=0.0):
    wire = _wire_from_points(points, z)
    face = Part.Face(wire)
    if face.isNull() or face.Area <= 0.0:
        raise GearSolidError("Could not build a face from the gear profile.")
    return face


def _extrude_profile(points, geom: GearGeometry):
    face = _face_from_points(points)
    solid = face.extrude(FreeCAD.Vector(0, 0, geom.parameters.face_width))
    return solid


def _loft_helical(points, geom: GearGeometry):
    width = geom.parameters.face_width
    twist = 2.0 * width * math.tan(geom.helix_angle_rad) / geom.reference_diameter
    sections = _section_count(twist, width)
    loft_points = _resample_closed(points, max_points=max(180, geom.parameters.teeth * 16))
    wires = []
    for index in range(sections):
        fraction = index / (sections - 1)
        z = width * fraction
        angle = twist * fraction
        rotated = [_rotate_z(point, angle) for point in loft_points]
        wires.append(_wire_from_points(rotated, z))
    try:
        solid = Part.makeLoft(wires, True, True)
    except Exception as exc:  # noqa: BLE001
        raise GearSolidError(f"Helical loft failed: {exc}") from exc
    if solid.isNull():
        raise GearSolidError("Helical loft produced an empty shape.")
    return solid


def _section_count(twist_rad: float, width: float) -> int:
    by_twist = int(abs(math.degrees(twist_rad)) / 6.0) + 2
    by_width = int(width / 2.5) + 2
    return max(3, min(12, max(by_twist, by_width)))


def _resample_closed(points, max_points: int):
    if len(points) <= max_points:
        return points
    closed = list(points)
    if closed[0] != closed[-1]:
        closed.append(closed[0])
    lengths = [0.0]
    for index in range(1, len(closed)):
        dx = closed[index][0] - closed[index - 1][0]
        dy = closed[index][1] - closed[index - 1][1]
        lengths.append(lengths[-1] + math.hypot(dx, dy))
    total = lengths[-1]
    if total <= 0.0:
        return points
    sampled = []
    target_count = max_points
    cursor = 0
    for i in range(target_count):
        target = total * i / target_count
        while cursor < len(lengths) - 2 and lengths[cursor + 1] < target:
            cursor += 1
        span = lengths[cursor + 1] - lengths[cursor]
        t = 0.0 if span <= 1e-12 else (target - lengths[cursor]) / span
        x = closed[cursor][0] + t * (closed[cursor + 1][0] - closed[cursor][0])
        y = closed[cursor][1] + t * (closed[cursor + 1][1] - closed[cursor][1])
        sampled.append((x, y))
    sampled.append(sampled[0])
    return sampled


def _cut_bore(solid, geom: GearGeometry):
    radius = geom.parameters.bore_diameter / 2.0
    height = geom.parameters.face_width + 2.0
    bore = Part.makeCylinder(radius, height, FreeCAD.Vector(0, 0, -1.0))
    cut = solid.cut(bore)
    return cut.removeSplitter()


def _make_internal_ring(tooth_space_solid, geom: GearGeometry):
    outer = Part.makeCylinder(
        geom.parameters.outer_diameter / 2.0,
        geom.parameters.face_width,
    )
    ring = outer.cut(tooth_space_solid)
    return ring.removeSplitter()


def _single_solid(shape):
    solids = list(shape.Solids)
    if len(solids) != 1:
        raise GearSolidError(f"Expected one solid, got {len(solids)}.")
    solid = solids[0]
    if not solid.isValid():
        solid.fix(1e-6, 1e-6, 1e-6)
    return solid


def _rotate_z(point, angle):
    cosine = math.cos(angle)
    sine = math.sin(angle)
    x, y = point
    return (x * cosine - y * sine, x * sine + y * cosine)
