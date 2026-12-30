"""Analytical phasing of two compatible cylindrical involute gears."""

from __future__ import annotations

import math
from dataclasses import dataclass

try:
    from .gear_math import GearGeometry, involute
    from .profile import transverse_profile_points
except ImportError:
    if __package__:
        raise
    from gear_math import GearGeometry, involute
    from profile import transverse_profile_points

PARAM_TOL = 1e-6
AXIS_PARALLEL_DEG = 0.01
OVERLAP_TOL = 1e-6
PENETRATION_TOL = 5e-3


class GearPhaseError(ValueError):
    """Raised when two gears cannot be phased."""


@dataclass
class GearPose:
    origin: tuple[float, float, float]
    axis: tuple[float, float, float]
    x_axis: tuple[float, float, float]
    geometry: GearGeometry


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(a):
    return math.sqrt(sum(value * value for value in a))


def _unit(a):
    length = _norm(a)
    if length <= 1e-15:
        raise GearPhaseError("A gear axis or direction is degenerate.")
    return tuple(value / length for value in a)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def pose_from_axes(origin, axis, x_axis, geometry) -> GearPose:
    axis_u = _unit(axis)
    x_proj = _sub(x_axis, _scale(axis_u, _dot(x_axis, axis_u)))
    return GearPose(tuple(origin), axis_u, _unit(x_proj), geometry)


def _helix_along_first_axis(gear1: GearPose, gear2: GearPose) -> float:
    beta2 = gear2.geometry.parameters.helix_angle_deg
    if _dot(gear1.axis, gear2.axis) < 0.0:
        return -beta2
    return beta2


def check_compatibility(gear1: GearPose, gear2: GearPose) -> None:
    p1 = gear1.geometry.parameters
    p2 = gear2.geometry.parameters
    if p1.internal and p2.internal:
        raise GearPhaseError("Internal-internal pairs cannot be phased.")
    if abs(p1.normal_module - p2.normal_module) > PARAM_TOL:
        raise GearPhaseError("Gears must have the same normal module.")
    if abs(p1.normal_pressure_angle_deg - p2.normal_pressure_angle_deg) > PARAM_TOL:
        raise GearPhaseError("Gears must have the same normal pressure angle.")
    if abs(abs(p1.helix_angle_deg) - abs(p2.helix_angle_deg)) > PARAM_TOL:
        raise GearPhaseError("Gears must have the same helix-angle magnitude.")
    beta1 = p1.helix_angle_deg
    beta2 = _helix_along_first_axis(gear1, gear2)
    if p1.internal or p2.internal:
        if abs(beta1 - beta2) > PARAM_TOL:
            raise GearPhaseError("Internal-external helical gears must have the same hand.")
    elif abs(beta1 + beta2) > PARAM_TOL:
        raise GearPhaseError("External helical gears must have opposite hands.")
    axis_dot = max(-1.0, min(1.0, abs(_dot(_unit(gear1.axis), _unit(gear2.axis)))))
    angle = math.degrees(math.acos(axis_dot))
    if angle > AXIS_PARALLEL_DEG:
        raise GearPhaseError("Gear axes must be parallel.")


def inverse_involute(value: float) -> float:
    if value < 0.0:
        raise GearPhaseError("Working pressure angle cannot be formed.")
    if value == 0.0:
        return 0.0
    angle = (3.0 * value) ** (1.0 / 3.0)
    for _ in range(20):
        tan_a = math.tan(angle)
        delta = (tan_a - angle - value) / (tan_a * tan_a)
        angle -= delta
        if abs(delta) < 1e-14:
            break
    if not (0.0 <= angle < 0.5 * math.pi):
        raise GearPhaseError("Working pressure angle cannot be formed.")
    return angle


def _pinion_and_ring(gear1: GearPose, gear2: GearPose):
    if gear1.geometry.parameters.internal:
        return gear2, gear1
    return gear1, gear2


def reference_center_distance(gear1: GearPose, gear2: GearPose) -> float:
    check_compatibility(gear1, gear2)
    d1 = gear1.geometry.reference_diameter
    d2 = gear2.geometry.reference_diameter
    if gear1.geometry.parameters.internal or gear2.geometry.parameters.internal:
        pinion, ring = _pinion_and_ring(gear1, gear2)
        if ring.geometry.parameters.teeth <= pinion.geometry.parameters.teeth:
            raise GearPhaseError("Internal gear must have more teeth than the pinion.")
        return 0.5 * (ring.geometry.reference_diameter - pinion.geometry.reference_diameter)
    return 0.5 * (d1 + d2)


def operating_center_distance(gear1: GearPose, gear2: GearPose) -> float:
    a_ref = reference_center_distance(gear1, gear2)
    alpha_n = math.radians(gear1.geometry.parameters.normal_pressure_angle_deg)
    alpha_t = math.radians(gear1.geometry.transverse_pressure_angle_deg)
    x1 = gear1.geometry.parameters.profile_shift
    x2 = gear2.geometry.parameters.profile_shift
    z1 = gear1.geometry.parameters.teeth
    z2 = gear2.geometry.parameters.teeth
    if gear1.geometry.parameters.internal or gear2.geometry.parameters.internal:
        pinion, ring = _pinion_and_ring(gear1, gear2)
        inv = involute(alpha_t) + 2.0 * math.tan(alpha_n) * (
            ring.geometry.parameters.profile_shift - pinion.geometry.parameters.profile_shift
        ) / (ring.geometry.parameters.teeth - pinion.geometry.parameters.teeth)
    else:
        inv = involute(alpha_t) + 2.0 * math.tan(alpha_n) * (x1 + x2) / (z1 + z2)
    alpha_wt = inverse_involute(inv)
    distance = a_ref * math.cos(alpha_t) / math.cos(alpha_wt)
    if distance <= 0.0:
        raise GearPhaseError("Operating center distance is not positive.")
    return distance


@dataclass
class ContactFrame:
    plane_point: tuple[float, float, float]
    axis: tuple[float, float, float]
    center1: tuple[float, float, float]
    center2: tuple[float, float, float]
    local_z1: float
    local_z2: float
    distance: float


def _face_scalars(pose: GearPose, origin, axis):
    width = pose.geometry.parameters.face_width
    p0 = _dot(_sub(pose.origin, origin), axis)
    p1 = _dot(_sub(_add(pose.origin, _scale(pose.axis, width)), origin), axis)
    return min(p0, p1), max(p0, p1)


def _axis_plane_hit(pose: GearPose, plane_point, axis):
    denom = _dot(pose.axis, axis)
    t = _dot(_sub(plane_point, pose.origin), axis) / denom
    return _add(pose.origin, _scale(pose.axis, t)), t


def build_contact_frame(gear1: GearPose, gear2: GearPose) -> ContactFrame:
    check_compatibility(gear1, gear2)
    axis = gear1.axis
    a0, a1 = _face_scalars(gear1, gear1.origin, axis)
    b0, b1 = _face_scalars(gear2, gear1.origin, axis)
    lo = max(a0, b0)
    hi = min(a1, b1)
    if hi - lo <= OVERLAP_TOL:
        raise GearPhaseError("Gear faces do not overlap along the common axis.")
    mid = 0.5 * (lo + hi)
    plane_point = _add(gear1.origin, _scale(axis, mid))
    center1, local_z1 = _axis_plane_hit(gear1, plane_point, axis)
    center2, local_z2 = _axis_plane_hit(gear2, plane_point, axis)
    delta = _sub(center2, center1)
    delta = _sub(delta, _scale(axis, _dot(delta, axis)))
    distance = _norm(delta)
    if distance <= 1e-12:
        raise GearPhaseError("Gear axes are coincident; a line of centers is undefined.")
    return ContactFrame(plane_point, axis, center1, center2, local_z1, local_z2, distance)


@dataclass
class PhaseResult:
    translation: tuple[float, float, float]
    rotation_rad: float
    center_distance: float
    contact_point: tuple[float, float, float]


def wrap_pi(angle: float) -> float:
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


def helix_twist(pose: GearPose, local_z: float) -> float:
    return 2.0 * local_z * math.tan(pose.geometry.helix_angle_rad) / pose.geometry.reference_diameter


def local_xy(pose: GearPose):
    return pose.x_axis, _unit(_cross(pose.axis, pose.x_axis))


def local_polar_angle(pose: GearPose, center, point, twist: float) -> float:
    x_axis, y_axis = local_xy(pose)
    delta = _sub(point, center)
    return math.atan2(_dot(delta, y_axis), _dot(delta, x_axis)) - twist


def half_angle(geom, radius: float) -> float:
    rb = geom.base_radius
    alpha_t = math.radians(geom.transverse_pressure_angle_deg)
    half_ref = geom.transverse_tooth_thickness / geom.reference_diameter
    if geom.parameters.internal:
        half_base = half_ref - involute(alpha_t)
        if radius <= rb + 1e-12:
            return max(1e-6, half_base)
        alpha_r = math.acos(max(-1.0, min(1.0, rb / radius)))
        return max(1e-6, half_base + involute(alpha_r))
    half_base = half_ref + involute(alpha_t)
    if radius <= rb + 1e-12:
        return half_base
    alpha_r = math.acos(max(-1.0, min(1.0, rb / radius)))
    return max(1e-6, half_base - involute(alpha_r))


def usable_radius_range(geom):
    if geom.parameters.internal:
        return max(geom.tip_radius, geom.base_radius), geom.root_radius
    return max(geom.root_radius, geom.base_radius), geom.tip_radius


def _rotate_about_axis(vector, axis, angle):
    cosine = math.cos(angle)
    sine = math.sin(angle)
    cross = _cross(axis, vector)
    dot = _dot(axis, vector)
    return (
        vector[0] * cosine + cross[0] * sine + axis[0] * dot * (1.0 - cosine),
        vector[1] * cosine + cross[1] * sine + axis[1] * dot * (1.0 - cosine),
        vector[2] * cosine + cross[2] * sine + axis[2] * dot * (1.0 - cosine),
    )


def _plane_basis(center1, center2, axis):
    x_axis = _unit(_sub(center2, center1))
    y_axis = _unit(_cross(axis, x_axis))
    x_axis = _unit(_cross(y_axis, axis))
    return x_axis, y_axis


def _tangent_point(center, radius, line_point, direction):
    normal = (-direction[1], direction[0])
    best = None
    for sign in (1.0, -1.0):
        candidate = (center[0] + sign * radius * normal[0], center[1] + sign * radius * normal[1])
        cross = abs((candidate[0] - line_point[0]) * direction[1] - (candidate[1] - line_point[1]) * direction[0])
        if best is None or cross < best[0]:
            best = (cross, candidate)
    return best[1]


def _working_pressure_angle(gear1, gear2, distance):
    a_ref = reference_center_distance(gear1, gear2)
    alpha_t = math.radians(gear1.geometry.transverse_pressure_angle_deg)
    cosine = a_ref * math.cos(alpha_t) / distance
    if abs(cosine) > 1.0 + 1e-12:
        raise GearPhaseError("Working pressure angle cannot be formed from the current center distance.")
    return math.acos(max(-1.0, min(1.0, cosine)))


def _lines_of_action(gear1, gear2, distance, alpha_w):
    internal = gear1.geometry.parameters.internal or gear2.geometry.parameters.internal
    rb1 = gear1.geometry.base_radius
    rb2 = gear2.geometry.base_radius
    if internal:
        if gear1.geometry.parameters.internal:
            pitch = (rb1 / math.cos(alpha_w), 0.0)
        else:
            pitch = (-(rb1 / math.cos(alpha_w)), 0.0)
    else:
        pitch = (rb1 / math.cos(alpha_w), 0.0)
    lines = []
    for sign in (1.0, -1.0):
        direction = _unit((math.sin(alpha_w), sign * math.cos(alpha_w)))
        t1 = _tangent_point((0.0, 0.0), rb1, pitch, direction)
        t2 = _tangent_point((distance, 0.0), rb2, pitch, direction)
        lines.append((t1, t2, direction))
    return lines


def _roll_contacts(pose, center, local_z, tangent, direction, flank):
    geom = pose.geometry
    rb = geom.base_radius
    twist = helix_twist(pose, local_z)
    theta_t = local_polar_angle(pose, center, tangent, twist)
    rmin, rmax = usable_radius_range(geom)
    teeth = geom.parameters.teeth
    pitch = 2.0 * math.pi / teeth
    half_base = half_angle(geom, rb)
    contacts = []
    for index in range(teeth):
        tooth = index * pitch
        if geom.parameters.internal:
            if flank == "right":
                origin = tooth - half_base
                phi = (origin - theta_t) % (2.0 * math.pi)
            else:
                origin = tooth + half_base
                phi = (theta_t - origin) % (2.0 * math.pi)
        else:
            if flank == "right":
                origin = tooth - half_base
                phi = (theta_t - origin) % (2.0 * math.pi)
            else:
                origin = tooth + half_base
                phi = (origin - theta_t) % (2.0 * math.pi)
        if phi <= 1e-12 or phi > 1.4:
            continue
        radius = rb * math.sqrt(1.0 + phi * phi)
        if radius < rmin - 1e-8 or radius > rmax + 1e-8:
            continue
        point = _add(tangent, _scale(direction, rb * phi))
        polar = local_polar_angle(pose, center, point, twist)
        ha = half_angle(geom, _norm(_sub(point, center)))
        target = tooth - ha if flank == "right" else tooth + ha
        if abs(wrap_pi(polar - target)) > 1e-5:
            continue
        contacts.append(point)
    return contacts


def _rotation_for_flank(pose, center, local_z, point, flank):
    geom = pose.geometry
    radius = _norm(_sub(point, center))
    rmin, rmax = usable_radius_range(geom)
    if radius < rmin - 1e-8 or radius > rmax + 1e-8:
        return []
    twist = helix_twist(pose, local_z)
    polar = local_polar_angle(pose, center, point, twist)
    ha = half_angle(geom, radius)
    teeth = geom.parameters.teeth
    pitch = 2.0 * math.pi / teeth
    rotations = []
    for index in range(teeth):
        target = index * pitch - ha if flank == "right" else index * pitch + ha
        rotations.append(wrap_pi(polar - target))
    return rotations


def _choose_rotation(rotations):
    best = None
    for angle in rotations:
        angle = wrap_pi(angle)
        if best is None or abs(angle) < abs(best) - 1e-12 or (
            abs(abs(angle) - abs(best)) <= 1e-12 and angle > best
        ):
            best = angle
    return best


def _rotate_xy(point, angle):
    cosine = math.cos(angle)
    sine = math.sin(angle)
    return (point[0] * cosine - point[1] * sine, point[0] * sine + point[1] * cosine)


def _profile_in_contact_plane(pose, center, local_z, plane_origin, plane_x, plane_y):
    twist = helix_twist(pose, local_z)
    local_x, local_y = local_xy(pose)
    points = []
    for point in transverse_profile_points(pose.geometry):
        rotated = _rotate_xy(point, twist)
        world = _add(center, _add(_scale(local_x, rotated[0]), _scale(local_y, rotated[1])))
        delta = _sub(world, plane_origin)
        points.append((_dot(delta, plane_x), _dot(delta, plane_y)))
    if points and points[0] != points[-1]:
        points.append(points[0])
    return points


def _point_in_polygon(point, polygon):
    x, y = point
    inside = False
    previous = polygon[-1]
    for current in polygon:
        xi, yi = current
        xj, yj = previous
        if (yi > y) != (yj > y):
            intersect_x = (xj - xi) * (y - yi) / (yj - yi) + xi
            if x < intersect_x:
                inside = not inside
        previous = current
    return inside


def _distance_point_to_polygon(point, polygon):
    best = None
    for index in range(len(polygon) - 1):
        ax, ay = polygon[index]
        bx, by = polygon[index + 1]
        vx, vy = bx - ax, by - ay
        length2 = vx * vx + vy * vy
        if length2 <= 1e-24:
            distance = math.hypot(point[0] - ax, point[1] - ay)
        else:
            t = max(0.0, min(1.0, ((point[0] - ax) * vx + (point[1] - ay) * vy) / length2))
            distance = math.hypot(point[0] - (ax + t * vx), point[1] - (ay + t * vy))
        if best is None or distance < best:
            best = distance
    return 0.0 if best is None else best


def _point_in_gear_material(point, polygon, internal):
    inside = _point_in_polygon(point, polygon)
    return (not inside) if internal else inside


def _polygon_bbox(polygon):
    xs = [point[0] for point in polygon]
    ys = [point[1] for point in polygon]
    return min(xs), min(ys), max(xs), max(ys)


def _point_near_bbox(point, bbox, pad):
    return bbox[0] - pad <= point[0] <= bbox[2] + pad and bbox[1] - pad <= point[1] <= bbox[3] + pad


def _max_profile_penetration(poly_a, poly_b, internal_a, internal_b):
    bbox_a = _polygon_bbox(poly_a)
    bbox_b = _polygon_bbox(poly_b)
    max_pen = 0.0
    for point in poly_a:
        if not _point_near_bbox(point, bbox_b, PENETRATION_TOL):
            continue
        if _point_in_gear_material(point, poly_b, internal_b):
            max_pen = max(max_pen, _distance_point_to_polygon(point, poly_b))
    for point in poly_b:
        if not _point_near_bbox(point, bbox_a, PENETRATION_TOL):
            continue
        if _point_in_gear_material(point, poly_a, internal_a):
            max_pen = max(max_pen, _distance_point_to_polygon(point, poly_a))
    return max_pen


def _refuse_if_phased_profiles_penetrate(gear1, gear2, frame, center2, rotation):
    plane_x, plane_y = _plane_basis(frame.center1, center2, frame.axis)
    rotated = GearPose(
        gear2.origin,
        gear2.axis,
        _rotate_about_axis(gear2.x_axis, gear2.axis, rotation),
        gear2.geometry,
    )
    profile1 = _profile_in_contact_plane(
        gear1, frame.center1, frame.local_z1, frame.center1, plane_x, plane_y
    )
    profile2 = _profile_in_contact_plane(
        rotated, center2, frame.local_z2, frame.center1, plane_x, plane_y
    )
    penetration = _max_profile_penetration(
        profile1,
        profile2,
        gear1.geometry.parameters.internal,
        gear2.geometry.parameters.internal,
    )
    if penetration > PENETRATION_TOL:
        raise GearPhaseError("Gear teeth interfere at the current center distance.")


def compute_phase(gear1, gear2, distance_mode, flank):
    if flank not in ("left", "right"):
        raise GearPhaseError("Contact flank must be left or right.")
    if distance_mode not in ("keep", "reference", "operating"):
        raise GearPhaseError("Unknown center-distance mode.")
    frame = build_contact_frame(gear1, gear2)
    if distance_mode == "reference":
        target = reference_center_distance(gear1, gear2)
    elif distance_mode == "operating":
        target = operating_center_distance(gear1, gear2)
    else:
        target = frame.distance
    direction = _unit(_sub(frame.center2, frame.center1))
    translation = _scale(direction, target - frame.distance)
    center2 = _add(frame.center2, translation)
    alpha_w = _working_pressure_angle(gear1, gear2, target)
    x_axis, y_axis = _plane_basis(frame.center1, center2, frame.axis)
    internal_pair = gear1.geometry.parameters.internal or gear2.geometry.parameters.internal
    gear1_flank = flank if not internal_pair else ("left" if flank == "right" else "right")
    if _dot(gear1.axis, gear2.axis) < 0.0:
        gear1_flank = "left" if gear1_flank == "right" else "right"
    solutions = []
    for t1, t2, line_dir in _lines_of_action(gear1, gear2, target, alpha_w):
        t1_w = _add(frame.center1, _add(_scale(x_axis, t1[0]), _scale(y_axis, t1[1])))
        t2_w = _add(frame.center1, _add(_scale(x_axis, t2[0]), _scale(y_axis, t2[1])))
        dir_w = _add(_scale(x_axis, line_dir[0]), _scale(y_axis, line_dir[1]))
        for sign in (1.0, -1.0):
            direction_w = _scale(dir_w, sign)
            contacts = _roll_contacts(
                gear1, frame.center1, frame.local_z1, t1_w, direction_w, gear1_flank
            )
            for point in contacts:
                for rotation in _rotation_for_flank(gear2, center2, frame.local_z2, point, flank):
                    rotated = GearPose(
                        gear2.origin,
                        gear2.axis,
                        _rotate_about_axis(gear2.x_axis, gear2.axis, rotation),
                        gear2.geometry,
                    )
                    generated = []
                    for sign2 in (1.0, -1.0):
                        generated.extend(
                            _roll_contacts(
                                rotated, center2, frame.local_z2, t2_w, _scale(dir_w, sign2), flank
                            )
                        )
                    if not any(_norm(_sub(point, other)) <= 1e-5 for other in generated):
                        continue
                    solutions.append((rotation, point))
    if not solutions:
        raise GearPhaseError("No usable involute flank contact is possible.")
    best_rot = _choose_rotation([item[0] for item in solutions])
    contact_world = next(point for rotation, point in solutions if abs(wrap_pi(rotation - best_rot)) <= 1e-9)
    _refuse_if_phased_profiles_penetrate(gear1, gear2, frame, center2, best_rot)
    return PhaseResult(translation, best_rot, target, contact_world)
