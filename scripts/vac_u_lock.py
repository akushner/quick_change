"""Vac-U-Lock stem adapter builder (SolidCraft)."""
from __future__ import annotations

import math

import geo
from config import BuildConfig

DOME_POLE_TRIM_Z = 0.01
STEM_PROFILE_SAMPLE_COUNT = 17

OLD_VAC_U_LOCK_PROFILE_PTS = (
    (0.0, 0.0),
    (8.0, 0.0),
    (8.0, 2.0),
    (7.5, 5.0),
    (6.5, 9.0),
    (6.0, 12.0),
    (6.0, 30.0),
    (6.2, 33.0),
    (7.0, 36.0),
    (8.5, 38.0),
    (9.0, 40.0),
    (8.5, 42.0),
    (7.0, 44.0),
    (6.2, 47.0),
    (6.0, 50.0),
    (6.0, 66.0),
    (6.2, 68.0),
    (7.0, 70.0),
    (7.5, 72.0),
    (7.5, 76.0),
    (6.5, 78.0),
    (4.0, 79.5),
    (0.0, 80.0),
)


def _radius_transition_points(
    start_r: float, end_r: float, start_z: float, end_z: float, n: int = STEM_PROFILE_SAMPLE_COUNT
) -> list[tuple[float, float]]:
    if math.isclose(start_z, end_z, abs_tol=1e-9):
        return [(end_r, end_z)]
    pts = []
    for i in range(n):
        t = i / (n - 1)
        blend = 0.5 * (1.0 - math.cos(math.pi * t))
        pts.append((start_r + (end_r - start_r) * blend, start_z + (end_z - start_z) * t))
    return pts


def _symmetric_lobe_points(
    shaft_r: float, lobe_r: float, center_z: float, length: float, n: int = STEM_PROFILE_SAMPLE_COUNT
) -> list[tuple[float, float]]:
    start_z = center_z - (length / 2.0)
    pts = []
    for i in range(n):
        t = i / (n - 1)
        lift = math.sin(math.pi * t) ** 2
        pts.append((shaft_r + (lobe_r - shaft_r) * lift, start_z + length * t))
    return pts


def _rounded_terminal_lobe_points(
    shaft_r: float, lobe_r: float, start_z: float, end_z: float, n: int = STEM_PROFILE_SAMPLE_COUNT
) -> list[tuple[float, float]]:
    peak_z = (start_z + end_z) / 2.0
    rise_n = (n // 2) + 1
    cap_n = n - rise_n + 1
    pts = []
    for i in range(rise_n):
        t = i / (rise_n - 1)
        blend = 0.5 * (1.0 - math.cos(math.pi * t))
        pts.append((shaft_r + (lobe_r - shaft_r) * blend, start_z + (peak_z - start_z) * t))
    for i in range(1, cap_n):
        theta = (math.pi / 2.0) * (i / (cap_n - 1))
        pts.append((max(0.0, lobe_r * math.cos(theta)), peak_z + (end_z - peak_z) * math.sin(theta)))
    return pts


def stem_profile_points(config: BuildConfig) -> list[tuple[float, float]]:
    """Closed revolve profile points (radius X, height Z) touching the Z axis cleanly."""
    vac = config.vac_u_lock_adapter
    shaft_r = vac.shaft_diameter / 2.0
    base_r = vac.base_diameter / 2.0
    lobe_r = vac.lobe_diameter / 2.0
    lower_start_z = vac.lower_lobe_center_z - (vac.lower_lobe_length / 2.0)
    tip_start_z = vac.stem_length - vac.tip_lobe_length

    pts: list[tuple[float, float]] = [
        (0.0, 0.0),
        (base_r, 0.0),
        (base_r, vac.base_collar_height),
    ]
    pts.extend(_radius_transition_points(base_r, shaft_r, vac.base_collar_height, vac.base_transition_height)[1:])
    pts.append((shaft_r, lower_start_z))
    pts.extend(_symmetric_lobe_points(shaft_r, lobe_r, vac.lower_lobe_center_z, vac.lower_lobe_length)[1:])
    pts.append((shaft_r, tip_start_z))
    pts.extend(_rounded_terminal_lobe_points(shaft_r, lobe_r, tip_start_z, vac.stem_length)[1:])
    # Force exact Z-axis closure at the tip
    pts[-1] = (0.0, vac.stem_length)
    # Remove any consecutive near-duplicate points
    clean = [pts[0]]
    for pt in pts[1:]:
        if math.hypot(pt[0] - clean[-1][0], pt[1] - clean[-1][1]) > 1e-4:
            clean.append(pt)
    return clean


def adapter_base_sections(
    config: BuildConfig,
    *,
    side_clearance: float,
    pin_gap: float,
    roof_z: float,
    z_offset: float = 0.0,
):
    start_y = config.adapter_start_y
    end_y = config.adapter_end_y_for_pin_gap(pin_gap)
    pts_floor = [
        (-(config.track_floor_x(start_y) - side_clearance), start_y),
        (+(config.track_floor_x(start_y) - side_clearance), start_y),
        (+(config.track_floor_x(end_y) - side_clearance), end_y),
        (-(config.track_floor_x(end_y) - side_clearance), end_y),
    ]
    pts_roof = [
        (-(config.track_roof_x(start_y) - side_clearance), start_y),
        (+(config.track_roof_x(start_y) - side_clearance), start_y),
        (+(config.track_roof_x(end_y) - side_clearance), end_y),
        (-(config.track_roof_x(end_y) - side_clearance), end_y),
    ]
    return [(z_offset, pts_floor), (z_offset + roof_z, pts_roof)]


def build_vac_u_lock_adapter(
    sc,
    config: BuildConfig,
    *,
    legacy_stem: bool = False,
    part_name: str = "vac_u_lock_adapter",
    title: str = "Vac-U-Lock adapter",
):
    vac = config.vac_u_lock_adapter
    p = sc.Part(part_name, title, "amber")

    # 1. Tapered dovetail adapter base (Z = 0 .. roof_z)
    p.loft(
        "XY",
        adapter_base_sections(
            config,
            side_clearance=vac.side_clearance,
            pin_gap=vac.pin_gap,
            roof_z=config.vac_u_lock_adapter_roof_z,
        ),
        "Adapter base",
    )

    dome_y = config.vac_u_lock_dome_y
    weld_z = config.vac_u_lock_weld_z

    # 2. Hemispherical dome at (0, dome_y, weld_z), upper half only
    p.raw(
        "solid.sphere",
        radius=vac.dome_radius,
        center=[0.0, dome_y, weld_z],
        operation="new",
        body_name="Dome",
        name="Dome sphere",
    )
    trim_r = vac.dome_radius * 2.5
    trim_box = geo.rect((-trim_r, dome_y - trim_r), (trim_r, dome_y + trim_r))
    p.cut(
        "XY",
        weld_z,
        trim_box,
        vac.dome_radius * 2.0,
        "Trim dome lower half",
        direction="negative",
        targets=["Dome"],
    )
    if not legacy_stem and DOME_POLE_TRIM_Z > 0:
        p.cut(
            "XY",
            weld_z + vac.dome_radius - DOME_POLE_TRIM_Z,
            trim_box,
            vac.dome_radius,
            "Trim dome pole",
            direction="positive",
            targets=["Dome"],
        )

    # 3. Revolved lobed stem shaft, pitched around X and positioned on dome
    pts = list(OLD_VAC_U_LOCK_PROFILE_PTS) if legacy_stem else stem_profile_points(config)
    stem_loop = geo.rounded(pts, 0.0)
    p.revolve(
        "XZ",
        0.0,
        stem_loop,
        "Z",
        "Stem shaft",
        body="Stem",
    )
    # Match legacy transform: translate(0, 0, dome_radius - embed_depth),
    # rotate(X, pitch_deg) around origin, then translate(0, dome_y, weld_z)
    p.raw(
        "solid.move",
        bodies=["Stem"],
        translate=[0.0, 0.0, vac.dome_radius - vac.embed_depth],
        name="Lift stem to dome",
    )
    p.raw(
        "solid.move",
        bodies=["Stem"],
        origin=[0.0, 0.0, 0.0],
        axis=[1.0, 0.0, 0.0],
        angle=vac.pitch_deg,
        translate=[0.0, dome_y, weld_z],
        name="Pitch and place stem",
    )

    # 4. Combine into single solid body
    p.combine(p.title, ["Dome", "Stem"], operation="join", name="Join dome and stem")

    p.write(
        print_point=(0.0, dome_y, 0.0),
        note="amber, flat on adapter underside (Z=0); pitched lobed stem needs tree support under lobes",
    )
    return p
