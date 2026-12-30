"""ISO 21771 / ISO 53 calculations for a single cylindrical gear."""

from __future__ import annotations

import math
from dataclasses import dataclass, field


class GearParameterError(ValueError):
    """Raised when gear parameters cannot produce a valid solid."""


@dataclass
class GearParameters:
    normal_module: float = 2.0
    teeth: int = 20
    normal_pressure_angle_deg: float = 20.0
    helix_angle_deg: float = 0.0
    face_width: float = 10.0
    internal: bool = False
    profile_shift: float = 0.0
    bore_diameter: float = 0.0
    outer_diameter: float = 0.0
    addendum_coefficient: float = 1.0
    dedendum_coefficient: float = 1.25
    root_fillet_coefficient: float = 0.38
    backlash: float = 0.0
    involute_points: int = 16


@dataclass
class GearGeometry:
    parameters: GearParameters
    transverse_module: float
    transverse_pressure_angle_deg: float
    reference_diameter: float
    base_diameter: float
    tip_diameter: float
    root_diameter: float
    form_diameter: float
    normal_tooth_thickness: float
    transverse_tooth_thickness: float
    root_fillet_radius: float
    helix_angle_rad: float
    warnings: list[str] = field(default_factory=list)

    @property
    def reference_radius(self) -> float:
        return self.reference_diameter / 2.0

    @property
    def base_radius(self) -> float:
        return self.base_diameter / 2.0

    @property
    def tip_radius(self) -> float:
        return self.tip_diameter / 2.0

    @property
    def root_radius(self) -> float:
        return self.root_diameter / 2.0


def involute(angle_rad: float) -> float:
    return math.tan(angle_rad) - angle_rad


def compute_geometry(params: GearParameters) -> GearGeometry:
    _validate_basic(params)

    mn = float(params.normal_module)
    z = int(params.teeth)
    alpha_n = math.radians(params.normal_pressure_angle_deg)
    beta = math.radians(params.helix_angle_deg)
    x = float(params.profile_shift)
    ha = float(params.addendum_coefficient)
    hf = float(params.dedendum_coefficient)

    mt = mn / math.cos(beta)
    alpha_t = math.atan(math.tan(alpha_n) / math.cos(beta))
    d = z * mt
    db = d * math.cos(alpha_t)

    if params.internal:
        tip_diameter = d - 2.0 * mn * (ha - x)
        root_diameter = d + 2.0 * mn * (hf + x)
        normal_thickness = mn * (math.pi / 2.0 - 2.0 * x * math.tan(alpha_n)) - params.backlash
    else:
        tip_diameter = d + 2.0 * mn * (ha + x)
        root_diameter = d - 2.0 * mn * (hf - x)
        normal_thickness = mn * (math.pi / 2.0 + 2.0 * x * math.tan(alpha_n)) - params.backlash

    transverse_thickness = normal_thickness / math.cos(beta)
    root_fillet_radius = max(0.0, params.root_fillet_coefficient * mn)

    geom = GearGeometry(
        parameters=params,
        transverse_module=mt,
        transverse_pressure_angle_deg=math.degrees(alpha_t),
        reference_diameter=d,
        base_diameter=db,
        tip_diameter=tip_diameter,
        root_diameter=root_diameter,
        form_diameter=db,
        normal_tooth_thickness=normal_thickness,
        transverse_tooth_thickness=transverse_thickness,
        root_fillet_radius=root_fillet_radius,
        helix_angle_rad=beta,
    )
    _validate_geometry(geom)
    geom.warnings.extend(_collect_warnings(geom))
    return geom


def _validate_basic(params: GearParameters) -> None:
    if params.normal_module <= 0.0:
        raise GearParameterError("Normal module must be greater than zero.")
    if params.teeth < 5:
        raise GearParameterError("Number of teeth must be at least 5.")
    if params.internal and params.teeth < 16:
        raise GearParameterError("Internal gears need at least 16 teeth.")
    if not (5.0 <= params.normal_pressure_angle_deg <= 35.0):
        raise GearParameterError("Normal pressure angle must be between 5° and 35°.")
    if abs(params.helix_angle_deg) >= 45.0:
        raise GearParameterError("Helix angle must be between -45° and 45°.")
    if params.face_width <= 0.0:
        raise GearParameterError("Face width must be greater than zero.")
    if params.addendum_coefficient <= 0.0:
        raise GearParameterError("Addendum coefficient must be greater than zero.")
    if params.dedendum_coefficient <= params.addendum_coefficient:
        raise GearParameterError("Dedendum coefficient must be greater than the addendum coefficient.")
    if params.root_fillet_coefficient < 0.0:
        raise GearParameterError("Root fillet coefficient cannot be negative.")
    if params.backlash < 0.0:
        raise GearParameterError("Backlash cannot be negative.")
    if params.involute_points < 4:
        raise GearParameterError("Involute sample count must be at least 4.")
    if params.bore_diameter < 0.0:
        raise GearParameterError("Bore diameter cannot be negative.")
    if params.internal and params.outer_diameter <= 0.0:
        raise GearParameterError("Internal gears require a positive outer diameter.")
    if not params.internal and params.outer_diameter < 0.0:
        raise GearParameterError("Outer diameter cannot be negative.")


def _validate_geometry(geom: GearGeometry) -> None:
    params = geom.parameters
    if geom.normal_tooth_thickness <= 0.0:
        raise GearParameterError("Tooth thickness is not positive. Reduce backlash or profile shift.")
    if geom.tip_diameter <= 0.0 or geom.root_diameter <= 0.0:
        raise GearParameterError("Tip or root diameter is not positive.")

    if params.internal:
        if not (geom.tip_diameter < geom.reference_diameter < geom.root_diameter):
            raise GearParameterError("Internal gear tip, reference, and root diameters are inconsistent.")
        if params.outer_diameter <= geom.root_diameter:
            raise GearParameterError("Outer diameter must be larger than the internal gear root diameter.")
        if geom.tip_diameter <= geom.base_diameter * 0.15:
            raise GearParameterError("Internal gear tip diameter is too small.")
    else:
        if not (geom.root_diameter < geom.reference_diameter < geom.tip_diameter):
            raise GearParameterError("External gear root, reference, and tip diameters are inconsistent.")
        if params.bore_diameter > 0.0 and params.bore_diameter >= geom.root_diameter:
            raise GearParameterError("Bore diameter must be smaller than the root diameter.")
        if geom.root_diameter <= 0.2 * params.normal_module:
            raise GearParameterError("Root diameter is too small.")


def _collect_warnings(geom: GearGeometry) -> list[str]:
    warnings: list[str] = []
    params = geom.parameters
    alpha_t = math.radians(geom.transverse_pressure_angle_deg)
    ha = params.addendum_coefficient
    z = params.teeth
    x = params.profile_shift

    if not params.internal:
        x_min = ha - (z * math.sin(alpha_t) ** 2) / 2.0
        if x + 1e-9 < x_min:
            warnings.append(
                "Undercut is likely for this tooth count and profile shift. "
                "The root is generated without a full trochoid."
            )
        if geom.root_diameter < geom.base_diameter:
            warnings.append(
                "Root circle is below the base circle; the flank is radial below the base circle."
            )
    else:
        if geom.tip_diameter < geom.base_diameter:
            warnings.append(
                "Internal tip circle is below the base circle; the flank is radial inside the base circle."
            )
    if abs(params.helix_angle_deg) > 30.0:
        warnings.append("Helix angles above 30° can make lofted teeth less accurate.")
    return warnings
