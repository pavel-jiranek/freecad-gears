"""Transverse involute tooth profiles for cylindrical gears."""

from __future__ import annotations

import math
from typing import Iterable

try:
    from .gear_math import GearGeometry, involute
except ImportError:
    if __package__:
        raise
    from gear_math import GearGeometry, involute

Point = tuple[float, float]


def transverse_profile_points(geom: GearGeometry) -> list[Point]:
    """Return a closed polyline of the transverse tooth profile."""
    teeth = geom.parameters.teeth
    pitch_angle = 2.0 * math.pi / teeth
    points: list[Point] = []
    for index in range(teeth):
        tooth = _tooth_points(geom, index * pitch_angle)
        if points:
            tooth = tooth[1:]
        points.extend(tooth)
    if not points:
        return points
    if _distance(points[0], points[-1]) > 1e-9:
        points.append(points[0])
    return points


def _tooth_points(geom: GearGeometry, center_angle: float) -> list[Point]:
    local = _internal_tooth_local(geom) if geom.parameters.internal else _external_tooth_local(geom)
    return [_rotate(point, center_angle) for point in local]


def _external_tooth_local(geom: GearGeometry) -> list[Point]:
    samples = geom.parameters.involute_points
    rb = geom.base_radius
    rf = geom.root_radius
    ra = geom.tip_radius
    rho = _usable_fillet(geom)
    half_pitch = math.pi / geom.parameters.teeth

    involute_start = rf if rf >= rb else rb
    flank = _sample_flank(geom, involute_start, ra, samples, internal=False)
    right_tip_angle = -flank[-1][1]
    left_tip_angle = flank[-1][1]
    right_base_angle = -flank[0][1]
    left_base_angle = flank[0][1]

    right_root_join, right_fillet, right_flank_start = _external_root_connection(
        rf, rb, rho, right_base_angle, samples
    )
    left_root_join, left_fillet, left_flank_end = _external_root_connection(
        rf, rb, rho, left_base_angle, samples
    )

    points: list[Point] = [_polar(rf, -half_pitch)]
    points.extend(
        _arc_points(rf, -half_pitch, math.atan2(right_root_join[1], right_root_join[0]), max(4, samples // 2))[1:]
    )
    points.extend(right_fillet)
    points.extend(right_flank_start)
    points.extend(_polar_flank(flank, sign=-1.0))
    points.extend(_arc_points(ra, right_tip_angle, left_tip_angle, max(4, samples // 2))[1:])
    points.extend(_polar_flank(list(reversed(flank)), sign=1.0)[1:])
    points.extend(reversed(left_flank_end))
    points.extend(reversed(left_fillet))
    points.append(left_root_join)
    points.extend(
        _arc_points(rf, math.atan2(left_root_join[1], left_root_join[0]), half_pitch, max(4, samples // 2))[1:]
    )
    if _distance(points[-1], _polar(rf, half_pitch)) > 1e-9:
        points.append(_polar(rf, half_pitch))
    return _dedupe(points)


def _internal_tooth_local(geom: GearGeometry) -> list[Point]:
    samples = geom.parameters.involute_points
    rb = geom.base_radius
    rf = geom.root_radius
    ra = geom.tip_radius
    half_pitch = math.pi / geom.parameters.teeth

    involute_start = ra if ra >= rb else rb
    flank = _sample_flank(geom, involute_start, rf, samples, internal=True)
    right_root_angle = -flank[-1][1]
    left_root_angle = flank[-1][1]
    right_tip_angle = -flank[0][1]
    left_tip_angle = flank[0][1]

    points: list[Point] = [_polar(rf, -half_pitch)]
    points.extend(_arc_points(rf, -half_pitch, right_root_angle, max(4, samples // 2))[1:])
    points.extend(_polar_flank(list(reversed(flank)), sign=-1.0)[1:])
    if ra < rb:
        points.extend(_radial_points(rb, ra, right_tip_angle, max(3, samples // 4))[1:])
        tip_right = right_tip_angle
        tip_left = left_tip_angle
    else:
        tip_right = right_tip_angle
        tip_left = left_tip_angle
    points.extend(_arc_points(ra, tip_right, tip_left, max(4, samples // 2))[1:])
    if ra < rb:
        points.extend(_radial_points(ra, rb, left_tip_angle, max(3, samples // 4))[1:])
    points.extend(_polar_flank(flank, sign=1.0)[1:])
    points.extend(_arc_points(rf, left_root_angle, half_pitch, max(4, samples // 2))[1:])
    if _distance(points[-1], _polar(rf, half_pitch)) > 1e-9:
        points.append(_polar(rf, half_pitch))
    return _dedupe(points)


def _sample_flank(
    geom: GearGeometry, r0: float, r1: float, samples: int, internal: bool
) -> list[tuple[float, float]]:
    radii = _linspace(min(r0, r1), max(r0, r1), samples)
    half = _internal_half_angle if internal else _external_half_angle
    return [(radius, half(geom, radius)) for radius in radii]


def _external_half_angle(geom: GearGeometry, radius: float) -> float:
    rb = geom.base_radius
    alpha_t = math.radians(geom.transverse_pressure_angle_deg)
    half_ref = geom.transverse_tooth_thickness / geom.reference_diameter
    half_base = half_ref + involute(alpha_t)
    if radius <= rb + 1e-12:
        return half_base
    alpha_r = math.acos(_clamp(rb / radius, -1.0, 1.0))
    return max(1e-6, half_base - involute(alpha_r))


def _internal_half_angle(geom: GearGeometry, radius: float) -> float:
    rb = geom.base_radius
    alpha_t = math.radians(geom.transverse_pressure_angle_deg)
    half_ref = geom.transverse_tooth_thickness / geom.reference_diameter
    half_base = half_ref - involute(alpha_t)
    if radius <= rb + 1e-12:
        return max(1e-6, half_base)
    alpha_r = math.acos(_clamp(rb / radius, -1.0, 1.0))
    return max(1e-6, half_base + involute(alpha_r))


def _external_root_connection(
    rf: float,
    rb: float,
    rho: float,
    flank_angle: float,
    samples: int,
) -> tuple[Point, list[Point], list[Point]]:
    """Return root join, fillet points, and radial points up to the involute start."""
    if rf >= rb:
        join = _polar(rf, flank_angle)
        return join, [], []

    if rho <= 1e-9 or rf <= rho:
        join = _polar(rf, flank_angle)
        radial = _radial_points(rf, rb, flank_angle, max(3, samples // 4))
        return join, [], radial[1:]

    sign = -1.0 if flank_angle < 0.0 else 1.0
    delta = math.asin(_clamp(rho / (rf + rho), -1.0, 1.0))
    center_angle = flank_angle + sign * delta
    center = _polar(rf + rho, center_angle)
    tangent_root = _polar(rf, center_angle)
    tangent_flank = _project_to_ray(center, flank_angle)
    fillet = _fillet_arc(
        center,
        tangent_root,
        tangent_flank,
        max(4, samples // 3),
        clockwise=(sign < 0.0),
    )
    radial = _radial_points(math.hypot(*tangent_flank), rb, flank_angle, max(3, samples // 4))
    return tangent_root, fillet[1:], radial[1:]


def _usable_fillet(geom: GearGeometry) -> float:
    rho = geom.root_fillet_radius
    max_rho = 0.45 * geom.parameters.normal_module
    return max(0.0, min(rho, max_rho))


def _polar_flank(flank: list[tuple[float, float]], sign: float) -> list[Point]:
    return [_polar(radius, sign * half_angle) for radius, half_angle in flank]


def _fillet_arc(center: Point, start: Point, end: Point, samples: int, clockwise: bool) -> list[Point]:
    a0 = math.atan2(start[1] - center[1], start[0] - center[0])
    a1 = math.atan2(end[1] - center[1], end[0] - center[0])
    if clockwise:
        while a1 > a0:
            a1 -= 2.0 * math.pi
    else:
        while a1 < a0:
            a1 += 2.0 * math.pi
    radius = _distance(start, center)
    points = []
    for i in range(samples):
        t = i / (samples - 1)
        angle = a0 + (a1 - a0) * t
        points.append((center[0] + radius * math.cos(angle), center[1] + radius * math.sin(angle)))
    return points


def _project_to_ray(point: Point, angle: float) -> Point:
    direction = (math.cos(angle), math.sin(angle))
    scale = point[0] * direction[0] + point[1] * direction[1]
    return (direction[0] * scale, direction[1] * scale)


def _radial_points(r0: float, r1: float, angle: float, samples: int) -> list[Point]:
    return [_polar(radius, angle) for radius in _linspace(r0, r1, samples)]


def _arc_points(radius: float, a0: float, a1: float, samples: int) -> list[Point]:
    if a1 < a0:
        a1 += 2.0 * math.pi
    return [_polar(radius, angle) for angle in _linspace(a0, a1, samples)]


def _linspace(a: float, b: float, samples: int) -> list[float]:
    if samples <= 1:
        return [a]
    return [a + (b - a) * i / (samples - 1) for i in range(samples)]


def _polar(radius: float, angle: float) -> Point:
    return (radius * math.cos(angle), radius * math.sin(angle))


def _rotate(point: Point, angle: float) -> Point:
    cosine = math.cos(angle)
    sine = math.sin(angle)
    return (point[0] * cosine - point[1] * sine, point[0] * sine + point[1] * cosine)


def _distance(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _dedupe(points: Iterable[Point], tol: float = 1e-9) -> list[Point]:
    cleaned: list[Point] = []
    for point in points:
        if not cleaned or _distance(point, cleaned[-1]) > tol:
            cleaned.append(point)
    return cleaned
