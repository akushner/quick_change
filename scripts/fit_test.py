"""Fast-printing fit-test coupon and stepped dovetail slider keys.

Tests every critical fit in one quick print (~1h, ~45 g) before printing the full harness:
  - Tapered 45 deg dovetail track with 3 notched slider keys (0.15 / 0.20 / 0.25 mm clearance)
  - Full-scale Concept 2 integral push-down thumb latch (exact cantilever length, 2.4 mm thickness,
    2.6 mm deflection pocket, 28 deg entry ramp, ribbed thumb pad) so you can physically test the
    click-in & slippery-hand push-down release!
  - One angled 2.5 mm webbing slot on the left rail
  - One O-ring anchor boss & 4 mm arched groove on the right rail
"""
from __future__ import annotations

import math

import geo
from config import BuildConfig
from harness import _o_ring_boss_loop, _o_ring_groove_loop, add_integral_thumb_latch


def build_fit_test(sc, config: BuildConfig, params: dict):
    """Build fit_test_track (with live Concept 2 thumb latch) and 3 stepped dovetail slider keys."""
    h = config.harness
    lt = config.harness_latch
    o_ring = config.harness_o_ring_boss

    # Span from Y = 68 (just ahead of latch beam root & O-ring boss) to Y = h.length (128)
    # Gives a compact 60 mm-long rear slice with the EXACT full-length Concept 2 cantilever latch!
    y0 = min(lt.beam_root_y - 4.0, config.harness_o_ring_boss_start_y - 2.0)  # ~45.5 or 68 -> keep compact!
    # Keep coupon compact (~64 mm long) by starting at Y = 64.0 and placing O-ring & slot test cleanly inside!
    y0 = 64.0
    y1 = h.length  # 128.0
    r_c = h.corner_fillet_radius

    # 1. Fit-test track coupon (rear 64 mm of the sleek flush harness + live thumb latch)
    p = sc.Part("fit_test_track", "Fit test track & latch coupon", "sand")
    pts_base = [
        (-config.outer_x(y0), y0),
        (config.outer_x(y0), y0),
        (config.outer_x(y1), y1),
        (-config.outer_x(y1), y1),
    ]
    p.prism("XY", 0.0, geo.rounded(pts_base, r_c), h.wall_top_z, "Coupon base")

    # Full-length through dovetail track cut (exact harness taper & 45 deg overhang)
    y_cut0 = y0 - 2.0
    y_cut1 = y1 + 2.0
    pts_floor = [
        (-config.track_floor_x(y_cut0), y_cut0),
        (config.track_floor_x(y_cut0), y_cut0),
        (config.track_floor_x(y_cut1), y_cut1),
        (-config.track_floor_x(y_cut1), y_cut1),
    ]
    pts_roof = [
        (-config.track_roof_x(y_cut0), y_cut0),
        (config.track_roof_x(y_cut0), y_cut0),
        (config.track_roof_x(y_cut1), y_cut1),
        (-config.track_roof_x(y_cut1), y_cut1),
    ]
    p.loft("XY", [(h.floor_z, pts_floor), (h.wall_top_z, pts_roof)], "Dovetail track cut", operation="cut")
    p.cut(
        "XY",
        h.wall_top_z - config.build.track_clearance_epsilon,
        geo.rounded(pts_roof, 0.0),
        config.build.track_clearance_height,
        "Track upper clearance",
    )

    # Full-scale Concept 2 integral push-down thumb latch right inside the coupon!
    if lt.enabled:
        add_integral_thumb_latch(
            p,
            config,
            y_root=lt.beam_root_y,
            y_catch=config.latch_catch_y,
            y_rear_edge=y1,
        )

    # Angled webbing slot test on left (-X) rail (exact upper slot position)
    slope = config.width_delta / h.length
    norm = math.hypot(slope, 1.0)
    ux, uy = slope / norm, 1.0 / norm
    half_s = (h.slot_length - h.slot_width) / 2.0
    slot_y = config.upper_slot_center_y
    cx = config.outer_x(slot_y) - h.slot_outer_offset - (h.slot_width / 2.0)
    p0 = (-(cx - ux * half_s), slot_y - uy * half_s)
    p1 = (-(cx + ux * half_s), slot_y + uy * half_s)
    p.cut("XY", -1.0, [geo.bar([p0, p1], h.slot_width)], h.wall_top_z + 2.0, "Webbing slot test")

    # O-ring anchor boss + groove test on right (+X) rail (centered at Y = 90.0 so it sits cleanly inside coupon)
    if o_ring.enabled:
        from dataclasses import replace

        test_cfg = replace(
            config,
            harness_o_ring_boss=replace(o_ring, center_y=90.0),
        )
        top_z = test_cfg.harness_o_ring_boss_top_z
        start_y = test_cfg.harness_o_ring_boss_start_y
        end_y = test_cfg.harness_o_ring_boss_end_y
        mid_y = test_cfg.harness_o_ring_boss_center_y
        p.prism("XY", 0.0, _o_ring_boss_loop(test_cfg, 1), top_z, "O-ring boss test", body="ORingBossTest")
        if o_ring.fillet_radius > 0:
            ox_m = test_cfg.outer_x(mid_y) + o_ring.boss_width
            ox_s = test_cfg.outer_x(start_y) + o_ring.boss_width
            ox_e = test_cfg.outer_x(end_y) + o_ring.boss_width
            p.fillet(
                edges=[
                    (ox_m, mid_y, top_z),
                    (ox_s, start_y, top_z / 2.0),
                    (ox_e, end_y, top_z / 2.0),
                ],
                radius=o_ring.fillet_radius,
                name="O-ring boss test fillet",
                body="ORingBossTest",
                tangent_chain=False,
            )
        p.combine(p.title, ["ORingBossTest"], operation="join", name="Join O-ring boss test")
        p.loft(
            "XZ",
            [
                (start_y - 0.25, ("loop", _o_ring_groove_loop(test_cfg, 1, start_y - 0.25))),
                (end_y + 0.25, ("loop", _o_ring_groove_loop(test_cfg, 1, end_y + 0.25))),
            ],
            "O-ring groove test",
            operation="cut",
        )

    p.write(
        print_point=(0.0, y0 + 5.0, 0.0),
        note=(
            "sand, flat on underside (Z=0); print FIRST to test dovetail fit, "
            "live Concept 2 thumb latch click/release, slot & O-ring groove"
        ),
    )

    # 2. Three stepped dovetail slider keys that click cleanly behind the live latch at Y = adapter_end_y!
    #    Each key spans Y = 86.0 .. adapter_end_y (112.4) so sliding it in engages the exact rear latch!
    ky0, ky1 = 86.0, config.adapter_end_y
    key_roof_z = config.track_vertical - config.adapter.z_clearance
    base_clr = config.adapter.side_clearance
    steps = (
        ("fit_test_key_tight", f"Fit key {base_clr - 0.05:.2f} mm (1 notch)", max(0.05, base_clr - 0.05), 1),
        ("fit_test_key_nom", f"Fit key {base_clr:.2f} mm (2 notches)", base_clr, 2),
        ("fit_test_key_loose", f"Fit key {base_clr + 0.05:.2f} mm (3 notches)", base_clr + 0.05, 3),
    )
    keys = []
    for nm, title, clr, notches in steps:
        k = sc.Part(nm, title, "sand")
        k_floor = [
            (-(config.track_floor_x(ky0) - clr), ky0),
            (+(config.track_floor_x(ky0) - clr), ky0),
            (+(config.track_floor_x(ky1) - clr), ky1),
            (-(config.track_floor_x(ky1) - clr), ky1),
        ]
        k_roof = [
            (-(config.track_roof_x(ky0) - clr), ky0),
            (+(config.track_roof_x(ky0) - clr), ky0),
            (+(config.track_roof_x(ky1) - clr), ky1),
            (-(config.track_roof_x(ky1) - clr), ky1),
        ]
        k.loft("XY", [(0.0, k_floor), (key_roof_z, k_roof)], "Dovetail key")
        tab_y = (ky0 + ky1) / 2.0
        tab = geo.rect((-9.0, tab_y - 4.5), (9.0, tab_y + 4.5), 1.5)
        k.prism("XY", key_roof_z - 0.2, tab, 6.2, "Grip tab")
        notch_loops = []
        y_tab_hi = tab_y + 4.5
        for idx in range(notches):
            nx = (idx - (notches - 1) / 2.0) * 3.8
            notch_loops.append(geo.rect((nx - 0.7, y_tab_hi - 1.4), (nx + 0.7, y_tab_hi + 0.5)))
        k.cut("XY", key_roof_z + 1.0, notch_loops, 6.0, "ID notches")
        k.write(
            print_point=(0.0, tab_y, 0.0),
            note=f"sand, flat on underside (Z=0); {notches} notch(es) = {clr:.2f} mm side clearance",
        )
        keys.append(k)

    return [p, *keys]
