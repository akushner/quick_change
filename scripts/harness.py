"""Harness plate builder (SolidCraft) with Concept 2 integral push-down thumb latch.

Supports both the default sleek flush harness with one-piece print-in-place
cantilever thumb latch (harness_latch.enabled = true) and the optional legacy
raised rear pin-boss layout (harness.pin_boss_enabled = true).
"""
from __future__ import annotations

import math

import geo
from config import BuildConfig


def _o_ring_boss_loop(config: BuildConfig, side_sign: int, overlap: float = 0.5):
    """2D XY outline for one side's O-ring anchor boss."""
    o_ring = config.harness_o_ring_boss
    start_y = config.harness_o_ring_boss_start_y
    end_y = config.harness_o_ring_boss_end_y
    inner_x_start = config.outer_x(start_y)
    inner_x_end = config.outer_x(end_y)
    root_blend = min(o_ring.fillet_radius, o_ring.boss_length / 2.5)

    def sx(x_val: float) -> float:
        return side_sign * x_val

    outer_start = (sx(inner_x_start + o_ring.boss_width), start_y)
    outer_end = (sx(inner_x_end + o_ring.boss_width), end_y)

    if root_blend <= 0:
        pts = [
            (sx(inner_x_start - overlap), start_y),
            outer_start,
            outer_end,
            (sx(inner_x_end - overlap), end_y),
        ]
        if side_sign < 0:
            pts = list(reversed(pts))
        return geo.rounded(pts, 0.0)

    front_arc_start = (sx(inner_x_start + root_blend), start_y)
    front_arc_end = (sx(config.outer_x(start_y + root_blend) - 0.05), start_y + root_blend)
    front_arc_mid = (
        sx(inner_x_start + (root_blend * 0.15)),
        start_y + (root_blend * 0.6),
    )
    rear_arc_start = (sx(inner_x_end + root_blend), end_y)
    rear_arc_end = (sx(config.outer_x(end_y - root_blend) - 0.05), end_y - root_blend)
    rear_arc_mid = (
        sx(inner_x_end + (root_blend * 0.15)),
        end_y - (root_blend * 0.6),
    )
    inner_front = (sx(config.outer_x(start_y + root_blend) - overlap), start_y + root_blend)
    inner_rear = (sx(config.outer_x(end_y - root_blend) - overlap), end_y - root_blend)

    segs = [
        ("L", front_arc_start, outer_start),
        ("L", outer_start, outer_end),
        ("L", outer_end, rear_arc_start),
        ("A", rear_arc_start, rear_arc_mid, rear_arc_end),
        ("L", rear_arc_end, inner_rear),
        ("L", inner_rear, inner_front),
        ("L", inner_front, front_arc_end),
        ("A", front_arc_end, front_arc_mid, front_arc_start),
    ]
    if side_sign < 0:
        segs = [
            (s[0], s[-1], s[1]) if s[0] == "L" else ("A", s[3], s[2], s[1])
            for s in reversed(segs)
        ]
    return geo._chain(segs)


def _o_ring_groove_loop(config: BuildConfig, side_sign: int, y_val: float, z_bot: float = -0.2):
    """2D XZ loop (in world X, Z) for the arched O-ring groove at a given Y."""
    o_ring = config.harness_o_ring_boss
    r = o_ring.groove_diameter / 2.0
    shoulder_z = o_ring.groove_depth - r
    side_x = config.outer_x(y_val)
    cx = side_sign * (side_x + o_ring.groove_center_offset_x)
    x_a = side_sign * (side_x + o_ring.groove_center_offset_x - r)
    x_b = side_sign * (side_x + o_ring.groove_center_offset_x + r)
    x_lo, x_hi = min(x_a, x_b), max(x_a, x_b)
    segs = [
        ("L", (x_lo, z_bot), (x_lo, shoulder_z)),
        ("A", (x_lo, shoulder_z), (cx, o_ring.groove_depth), (x_hi, shoulder_z)),
        ("L", (x_hi, shoulder_z), (x_hi, z_bot)),
        ("L", (x_hi, z_bot), (x_lo, z_bot)),
    ]
    return geo._chain(segs)


def thumb_latch_side_profile(
    y_root: float,
    y_catch: float,
    y_end: float,
    *,
    floor_z: float,
    beam_thickness: float,
    catch_height: float,
    catch_flat_length: float,
    ramp_length: float,
    undercut_x: float,
):
    """YZ profile (Y, Z) of the integral push-down cantilever latch + ramped catch + ribbed thumb pad."""
    z_bot = floor_z - beam_thickness
    z_peak = floor_z + catch_height
    y_ramp_end = y_catch + catch_flat_length + ramp_length
    y_pad_start = y_ramp_end + 0.8

    pts = [
        (y_root, z_bot),
        (y_end - 1.4, z_bot),
        (y_end, z_bot + 1.4),
        (y_end, floor_z + 1.2),
        # Three smooth transverse grip ribs for effortless slippery-hand thumb pressure
        (y_end - 1.2, floor_z + 1.6),
        (y_end - 2.2, floor_z + 0.8),
        (y_end - 3.4, floor_z + 1.5),
        (y_end - 4.4, floor_z + 0.7),
        (y_end - 5.6, floor_z + 1.4),
        (y_end - 6.6, floor_z + 0.6),
        (y_pad_start, floor_z + 0.4),
        # Smooth ~28 deg entry ramp rising to catch crest
        (y_ramp_end, floor_z),
        (y_catch + catch_flat_length, z_peak),
        (y_catch, z_peak),
        # Subtle ~4 deg undercut locking wall (wedges tighter under pull-out load)
        (y_catch + undercut_x, floor_z),
        (y_root, floor_z),
    ]
    return geo.rounded(pts, 0.0)


def add_integral_thumb_latch(
    p,
    config: BuildConfig,
    *,
    y_root: float,
    y_catch: float,
    y_rear_edge: float,
):
    """Cut the U-slot/recess and join the monolithic Concept 2 cantilever thumb latch."""
    h = config.harness
    lt = config.harness_latch

    half_slot = (lt.beam_width / 2.0) + lt.slot_gap
    half_scallop = (lt.pad_width / 2.0) + lt.pad_scallop_gap
    y_end = y_rear_edge - lt.pad_end_inset
    y_ramp_end = y_catch + lt.catch_flat_length + lt.ramp_length
    y_pad_start = y_ramp_end + 0.8

    # 1. Clear the floor in the cantilever & thumb-pad zone (Z = 0 .. floor_z + 1)
    u_cut = geo.rect((-half_slot, y_root + 2.0), (half_slot, y_rear_edge + 4.0), 0.0)
    p.cut("XY", -1.0, [u_cut], h.floor_z + 2.5, "Latch cantilever U-slot")

    scallop_cut = geo.rect((-half_scallop, y_ramp_end - 0.3), (half_scallop, y_rear_edge + 5.0), 3.0)
    p.cut("XY", -1.0, [scallop_cut], h.wall_top_z + 3.0, "Rear thumb scallop")

    # 2. Join the integral cantilever beam, ramped catch, and ribbed thumb pad (overlaps root by 2 mm)
    side_prof = thumb_latch_side_profile(
        y_root,
        y_catch,
        y_end,
        floor_z=h.floor_z,
        beam_thickness=lt.beam_thickness,
        catch_height=lt.catch_height,
        catch_flat_length=lt.catch_flat_length,
        ramp_length=lt.ramp_length,
        undercut_x=lt.undercut_x,
    )
    p.prism("YZ", -(lt.beam_width / 2.0), side_prof, lt.beam_width, "Integral cantilever latch")

    # Contoured wider thumb-pad wings flush at z_bot (single clean flat Z=z_bot underside face)
    z_bot = h.floor_z - lt.beam_thickness
    pad_wings = geo.rect(
        (-(lt.pad_width / 2.0), y_pad_start + 0.35),
        (lt.pad_width / 2.0, y_end - 1.45),
        2.2,
    )
    p.prism("XY", z_bot, pad_wings, (h.floor_z + 0.55) - z_bot, "Thumb pad wings")


def build_harness_plate(sc, config: BuildConfig, params: dict):
    h = config.harness
    lt = config.harness_latch
    o_ring = config.harness_o_ring_boss
    p = sc.Part("harness_plate", "Harness plate", "slate")

    # 1. Main tapered plate (either flush to h.length, or split at boss_y0 for optional legacy pin boss)
    if h.pin_boss_enabled and h.boss_top_z > h.wall_top_z:
        boss_y0 = h.length - h.boss_length
        pts_base = [
            (-config.outer_x(0.0), 0.0),
            (config.outer_x(0.0), 0.0),
            (config.outer_x(boss_y0), boss_y0),
            (-config.outer_x(boss_y0), boss_y0),
        ]
        p.prism(
            "XY",
            0.0,
            geo.rounded(pts_base, [h.corner_fillet_radius, h.corner_fillet_radius, 0.0, 0.0]),
            params["wall_top_z"],
            "Harness base",
        )
        if h.top_fillet_radius > 0:
            p.fillet(
                edges=[(0.0, 0.0, h.wall_top_z)],
                radius=params["top_fillet_r"],
                name="Main top perimeter fillet",
                body=p.title,
                tangent_chain=True,
            )
        pts_boss = [
            (-config.outer_x(boss_y0), boss_y0),
            (config.outer_x(boss_y0), boss_y0),
            (config.outer_x(h.length), h.length),
            (-config.outer_x(h.length), h.length),
        ]
        p.prism(
            "XY",
            0.0,
            geo.rounded(pts_boss, [0.0, 0.0, h.corner_fillet_radius, h.corner_fillet_radius]),
            params["boss_top_z"],
            "Rear pin boss",
        )
        if h.top_fillet_radius > 0:
            p.fillet(
                edges=[(0.0, h.length, h.boss_top_z)],
                radius=params["top_fillet_r"],
                name="Rear boss top fillet",
                body=p.title,
                tangent_chain=True,
            )
    else:
        pts_base = [
            (-config.outer_x(0.0), 0.0),
            (config.outer_x(0.0), 0.0),
            (config.outer_x(h.length), h.length),
            (-config.outer_x(h.length), h.length),
        ]
        p.prism(
            "XY",
            0.0,
            geo.rounded(pts_base, h.corner_fillet_radius),
            params["wall_top_z"],
            "Harness base",
        )
        if h.top_fillet_radius > 0:
            p.fillet(
                edges=[(0.0, 0.0, h.wall_top_z)],
                radius=params["top_fillet_r"],
                name="Top perimeter fillet",
                body=p.title,
                tangent_chain=True,
            )

    # 2. Tapered 45 deg dovetail track cut + upper clearance cut
    y_start = h.track_start_y
    y_end = h.length + config.build.track_overshoot_y
    pts_floor = [
        (-config.track_floor_x(y_start), y_start),
        (config.track_floor_x(y_start), y_start),
        (config.track_floor_x(y_end), y_end),
        (-config.track_floor_x(y_end), y_end),
    ]
    pts_roof = [
        (-config.track_roof_x(y_start), y_start),
        (config.track_roof_x(y_start), y_start),
        (config.track_roof_x(y_end), y_end),
        (-config.track_roof_x(y_end), y_end),
    ]
    p.loft(
        "XY",
        [(params["floor_z"], pts_floor), (params["wall_top_z"], pts_roof)],
        "Dovetail track cut",
        operation="cut",
    )
    p.cut(
        "XY",
        h.wall_top_z - config.build.track_clearance_epsilon,
        geo.rounded(pts_roof, 0.0),
        config.build.track_clearance_height,
        "Track upper clearance",
    )

    # 3. Four angled rounded webbing slots parallel to the tapered side walls
    slope = config.width_delta / h.length
    norm = math.hypot(slope, 1.0)
    ux, uy = slope / norm, 1.0 / norm
    half_straight = (h.slot_length - h.slot_width) / 2.0
    slot_loops = []
    for y_slot in (config.lower_slot_center_y, config.upper_slot_center_y):
        cx = config.outer_x(y_slot) - h.slot_outer_offset - (h.slot_width / 2.0)
        for sign in (1.0, -1.0):
            p0 = (sign * (cx - ux * half_straight), y_slot - uy * half_straight)
            p1 = (sign * (cx + ux * half_straight), y_slot + uy * half_straight)
            slot_loops.append(geo.bar([p0, p1], h.slot_width))
    p.cut("XY", -1.0, slot_loops, max(h.wall_top_z, h.boss_top_z) + 2.0, "Webbing slots")

    # 4. Retaining mechanism: Concept 2 integral push-down thumb latch (or optional legacy pin bore)
    if lt.enabled:
        add_integral_thumb_latch(
            p,
            config,
            y_root=lt.beam_root_y,
            y_catch=config.latch_catch_y,
            y_rear_edge=h.length,
        )
    elif h.pin_boss_enabled:
        p.hole(
            "YZ",
            -config.build.pin_hole_cut_length / 2.0,
            (config.pin_hole_y, h.pin_hole_z),
            params["pin_hole_d"],
            config.build.pin_hole_cut_length,
            "Pin hole",
        )

    # 5. Mirrored O-ring anchor bosses with outer fillets and arched bottom grooves
    if o_ring.enabled:
        boss_names = []
        top_z = config.harness_o_ring_boss_top_z
        start_y = config.harness_o_ring_boss_start_y
        end_y = config.harness_o_ring_boss_end_y
        mid_y = config.harness_o_ring_boss_center_y

        for side_sign, tag in ((1, "R"), (-1, "L")):
            bname = f"O-ring boss {tag}"
            boss_names.append(bname)
            p.prism(
                "XY",
                0.0,
                _o_ring_boss_loop(config, side_sign),
                top_z,
                f"O-ring boss {tag}",
                body=bname,
            )
            if o_ring.fillet_radius > 0:
                outer_x_mid = side_sign * (config.outer_x(mid_y) + o_ring.boss_width)
                outer_x_start = side_sign * (config.outer_x(start_y) + o_ring.boss_width)
                outer_x_end = side_sign * (config.outer_x(end_y) + o_ring.boss_width)
                fillet_edges = [
                    (outer_x_mid, mid_y, top_z),
                    (outer_x_start, start_y, top_z / 2.0),
                    (outer_x_end, end_y, top_z / 2.0),
                ]
                if o_ring.bottom_fillet:
                    fillet_edges.append((outer_x_mid, mid_y, 0.0))
                p.fillet(
                    edges=fillet_edges,
                    radius=o_ring.fillet_radius,
                    name=f"O-ring boss {tag} fillet",
                    body=bname,
                    tangent_chain=False,
                )

        p.combine(p.title, boss_names, operation="join", name="Join O-ring bosses")

        pad_y = 0.25
        for side_sign, tag in ((1, "R"), (-1, "L")):
            y0 = start_y - pad_y
            y1 = end_y + pad_y
            p.loft(
                "XZ",
                [
                    (y0, ("loop", _o_ring_groove_loop(config, side_sign, y0))),
                    (y1, ("loop", _o_ring_groove_loop(config, side_sign, y1))),
                ],
                f"O-ring groove {tag}",
                operation="cut",
            )

    note = (
        "slate, flat on underside (Z=0); Concept 2 integral thumb latch "
        "(build-plate breakaway support under 2.6 mm floor recess)"
        if lt.enabled
        else "slate, flat on underside (Z=0); 45 deg dovetail overhangs + 6.2 mm pin bore"
    )
    print_pt = (
        (config.outer_x(config.harness_o_ring_boss_center_y) + o_ring.boss_width - 1.5,
         config.harness_o_ring_boss_center_y,
         0.0)
        if o_ring.enabled
        else (0.0, 35.0, 0.0)
    )
    p.write(print_point=print_pt, note=note)
    return p


def build_retaining_pin(sc, config: BuildConfig):
    """Optional legacy 6 mm steel retaining pin (only used when harness.pin_boss_enabled is true)."""
    h = config.harness
    pin_d = h.pin_hole_diameter - 0.2
    half_len = config.outer_x(config.pin_hole_y) + 6.0
    p = sc.Part("retaining_pin", "Retaining pin (6 mm)", "steel", hardware=True)
    p.disc(
        "YZ",
        -half_len,
        (config.pin_hole_y, h.pin_hole_z),
        pin_d,
        half_len * 2.0,
        "Pin shaft",
    )
    p.write(note="6 mm clevis/dowel pin (hardware)")
    return p
