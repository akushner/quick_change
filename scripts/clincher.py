"""Mock toy reference body and split clincher builders (SolidCraft).

Supports both organic_buttress (trapezoid -> shoulder ellipse -> top ellipse)
and legacy_rectangular styles, with configurable vertical dovetail clearance
(adapter.z_clearance) so clincher halves slide effortlessly in the track.
"""
from __future__ import annotations

import geo
from config import BuildConfig, ToyProfile
from vac_u_lock import adapter_base_sections


def _toy_lathe_loop(profile: ToyProfile, *, bottom_pad: float = 0.0, top_pad: float = 0.0):
    """Closed XZ profile (radius X >= 0, height Z) touching Z axis cleanly."""
    r_base = profile.base_diameter / 2.0
    r_neck = profile.neck_diameter / 2.0
    r_shaft = profile.shaft_diameter / 2.0
    z_bot = -bottom_pad
    z_top = profile.total_height + top_pad

    segs = [
        ("L", (0.0, z_bot), (r_base, z_bot)),
        ("L", (r_base, z_bot), (r_base, profile.straight_height)),
        (
            "A",
            (r_base, profile.straight_height),
            (profile.bell_mid_radius, profile.bell_mid_height),
            (r_neck, profile.neck_height),
        ),
        (
            "A",
            (r_neck, profile.neck_height),
            (profile.shaft_mid_radius, profile.shaft_mid_height),
            (r_shaft, profile.shaft_height),
        ),
        ("L", (r_shaft, profile.shaft_height), (r_shaft, z_top)),
        ("L", (r_shaft, z_top), (0.0, z_top)),
        ("L", (0.0, z_top), (0.0, z_bot)),
    ]
    return geo._chain(segs)


def build_mock_toy(sc, profile: ToyProfile, config: BuildConfig):
    """Reference toy body (non-printed hardware) for assembly & fit verification."""
    p = sc.Part("mock_toy", f"Mock toy ({profile.name})", "coral", opacity=0.55, hardware=True)
    p.revolve("XZ", 0.0, _toy_lathe_loop(profile), "Z", "Toy revolve")
    # Seated directly on top of the clincher's adapter base floor (Z = floor_z + z_clearance)
    seat_z = config.harness.floor_z + config.adapter.z_clearance
    p.raw(
        "solid.move",
        bodies=[p.title],
        translate=[0.0, config.toy_center_y, seat_z],
        name="Place mock toy",
    )
    p.write(note=f"reference profile {profile.name} (not printed)")
    return p


def _clincher_base_pts_symmetric(config: BuildConfig) -> list[tuple[float, float]]:
    """Trapezoidal roof footprint starting at top-center (0, end_y) so loft seam lies on X=0."""
    gap = config.adapter.side_clearance
    y0 = config.adapter_start_y
    y1 = config.adapter_end_y
    x0 = config.track_roof_x(y0) - gap
    x1 = config.track_roof_x(y1) - gap
    return [
        (0.0, y1),
        (-x1, y1),
        (-x0, y0),
        (x0, y0),
        (x1, y1),
    ]


def _build_clincher_half(
    sc,
    profile: ToyProfile,
    config: BuildConfig,
    *,
    half: str,
    style: str,
    part_name: str,
    title: str,
):
    """Build either 'bottom' (Y <= split_y) or 'top' (Y >= split_y) clincher half."""
    assert half in ("bottom", "top")
    clincher = config.clincher
    z_clr = config.adapter.z_clearance
    body_start_z = config.harness.floor_z + z_clr
    top_z = config.clincher_top_z(profile) + z_clr
    cy = config.toy_center_y
    p = sc.Part(part_name, title, "teal")

    # 1. Loft the clincher upper shell from Z = floor_z + z_clr to top_z
    #    (keeps z_clr air gap above the harness Z=10 top rails!)
    if style == "organic_buttress":
        base_pts = _clincher_base_pts_symmetric(config)
        sections = [
            (body_start_z, base_pts),
            (
                clincher.shoulder_z + z_clr,
                (
                    "ellipse",
                    (0.0, cy),
                    (0.0, cy + clincher.shoulder_half_length),
                    clincher.shoulder_half_width,
                ),
            ),
            (
                top_z,
                (
                    "ellipse",
                    (0.0, cy),
                    (0.0, cy + clincher.top_half_length),
                    clincher.top_half_width,
                ),
            ),
        ]
        p.loft("XY", sections, "Organic buttress body")
        fillet_r = clincher.top_fillet_radius
    elif style == "legacy_rectangular":
        y0, y1 = config.adapter_start_y, config.adapter_end_y
        hw = clincher.legacy_top_half_width
        gap = config.adapter.side_clearance
        x0 = config.track_roof_x(y0) - gap
        x1 = config.track_roof_x(y1) - gap
        pts_base = [(-x0, y0), (x0, y0), (x1, y1), (-x1, y1)]
        pts_top = [(-hw, y0), (hw, y0), (hw, y1), (-hw, y1)]
        p.loft("XY", [(body_start_z, pts_base), (top_z, pts_top)], "Legacy rectangular body")
        fillet_r = clincher.legacy_top_fillet_radius
    else:
        raise ValueError(f"Unknown clincher style '{style}'")

    if fillet_r > 0:
        edge_pt = (
            (0.0, config.adapter_start_y, top_z)
            if style == "legacy_rectangular"
            else (0.0, cy + clincher.top_half_length, top_z)
        )
        p.fillet(
            edges=[edge_pt],
            radius=fillet_r,
            name="Clincher top fillet",
            body=p.title,
            tangent_chain=True,
        )

    # 2. When z_clearance > 0, bridge the short vertical neck (roof_z .. body_start_z) inside
    #    the track-roof footprint before cutting the toy cavity so it fuses cleanly to AdapterBase.
    roof_z = config.track_vertical - z_clr
    if z_clr > 0:
        neck_pts = _clincher_base_pts_symmetric(config)
        p.prism(
            "XY",
            roof_z,
            geo.rounded(neck_pts, 0.0),
            (body_start_z - roof_z) + 0.05,
            "Dovetail clearance neck",
        )

    # 3. Cut toy cavity BEFORE joining adapter base (keeps the solid adapter base floor intact!)
    p.revolve(
        "XZ",
        0.0,
        _toy_lathe_loop(
            profile,
            bottom_pad=config.build.toy_cutter_bottom_pad,
            top_pad=config.build.toy_cutter_top_pad,
        ),
        "Z",
        "Toy cutter",
        body="ToyCutter",
    )
    p.raw(
        "solid.move",
        bodies=["ToyCutter"],
        translate=[0.0, cy, body_start_z],
        name="Place toy cutter",
    )
    p.combine(p.title, ["ToyCutter"], operation="cut", name="Cut toy cavity")

    # 4. Build tapered dovetail adapter base (Z = 0 .. roof_z) and join
    p.loft(
        "XY",
        adapter_base_sections(
            config,
            side_clearance=config.adapter.side_clearance,
            pin_gap=config.adapter.pin_gap,
            roof_z=roof_z,
        ),
        "Adapter base",
        body="AdapterBase",
    )
    p.combine(p.title, ["AdapterBase"], operation="join", name="Join adapter base")

    # 5. Split at Y = split_y by trimming the unwanted half cleanly
    trim_span = 200.0
    trim_box = geo.rect((-trim_span, -10.0), (trim_span, top_z + 20.0))
    if half == "bottom":
        p.cut("XZ", config.split_y, trim_box, trim_span, "Keep bottom half", direction="positive")
        print_y = (config.adapter_start_y + config.split_y) / 2.0
    else:
        p.cut("XZ", config.split_y, trim_box, trim_span, "Keep top half", direction="negative")
        print_y = (config.split_y + config.adapter_end_y) / 2.0

    p.write(
        print_point=(0.0, print_y, 0.0),
        note=(
            f"teal ({style}), flat on adapter underside (Z=0); "
            "curved toy cavity overhang uses 30 deg auto tree support"
        ),
    )
    return p


def build_clinchers(sc, profile: ToyProfile, config: BuildConfig, style: str):
    bottom = _build_clincher_half(
        sc,
        profile,
        config,
        half="bottom",
        style=style,
        part_name="clincher_bottom_cradle",
        title="Clincher bottom cradle",
    )
    top = _build_clincher_half(
        sc,
        profile,
        config,
        half="top",
        style=style,
        part_name="clincher_top_lock",
        title="Clincher top lock",
    )
    return bottom, top
