#!/usr/bin/env python3
"""Build SolidCraft prototypes and multi-view comparison renderings for 3 latch concepts:

  1. Concept 1 — Snap-in Replaceable Push-Down Thumb Latch (2-piece, 100% support-free)
  2. Concept 2 — One-Piece Print-in-Place Push-Down Thumb Latch (monolithic)
  3. Concept 3 — Dual Side-Squeeze Seesaw Rail Latch (monolithic, solid Z=0 floor)

Outputs labeled 2x2 multi-view PNG sheets into snapshots/concepts/.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "lib"))
sys.path.insert(0, str(HERE))

import config as cfg_mod  # noqa: E402
import geo  # noqa: E402
import solidcraft as sc  # noqa: E402
from harness import _o_ring_boss_loop, _o_ring_groove_loop  # noqa: E402

CLI = os.environ.get("SOLIDCRAFT_CLI", "solidcraft-cli")
WORK = HERE / "build" / "concepts"
OUT = REPO / "snapshots" / "concepts"


def _run_sc(script_path: Path, save_path: Path):
    r = subprocess.run(
        [CLI, "run", str(script_path), "--save", str(save_path), "--quiet"],
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"solidcraft-cli failed on {script_path.name}:\n{r.stdout}\n{r.stderr}")


def _snapshot(design: Path, out_png: Path, camera: dict, *, width=1000, height=750,
              section: str | None = None, body_overrides: list[str] | None = None):
    empty = WORK / "empty.json"
    empty.write_text('{"commands":[]}', encoding="utf-8")
    cmd = [
        CLI, "snapshot", str(empty),
        "--in", str(design),
        "--out", str(out_png),
        "--camera", json.dumps(camera),
        "--width", str(width),
        "--height", str(height),
        "--no-grid", "--no-axes",
    ]
    if section:
        cmd += ["--section", section]
    for ov in (body_overrides or []):
        cmd += ["--body", ov]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"snapshot failed for {out_png.name}:\n{r.stdout}\n{r.stderr}")


def _add_sleek_harness_base(p: sc.Part, cfg: cfg_mod.BuildConfig, length: float):
    """Build flush 10 mm harness plate (no 15 mm rear bosses), dovetail track, slots, O-ring bosses."""
    h = cfg.harness
    o_ring = cfg.harness_o_ring_boss

    def outer_x(y: float) -> float:
        return (h.bottom_width / 2.0) + (cfg.width_delta * (y / h.length))

    pts_base = [
        (-outer_x(0.0), 0.0),
        (outer_x(0.0), 0.0),
        (outer_x(length), length),
        (-outer_x(length), length),
    ]
    p.prism("XY", 0.0, geo.rounded(pts_base, h.corner_fillet_radius), h.wall_top_z, "Harness base")
    if h.top_fillet_radius > 0:
        p.fillet(
            edges=[(0.0, 0.0, h.wall_top_z)],
            radius=h.top_fillet_radius,
            name="Top perimeter fillet",
            body=p.title,
            tangent_chain=True,
        )

    # Tapered 45 deg dovetail track cut + upper clearance cut
    y_start = h.track_start_y
    y_end = length + 20.0
    pts_floor = [
        (-(outer_x(y_start) - h.rail_width), y_start),
        (+(outer_x(y_start) - h.rail_width), y_start),
        (+(outer_x(y_end) - h.rail_width), y_end),
        (-(outer_x(y_end) - h.rail_width), y_end),
    ]
    pts_roof = [
        (-(outer_x(y_start) - h.rail_width - h.dovetail_horizontal), y_start),
        (+(outer_x(y_start) - h.rail_width - h.dovetail_horizontal), y_start),
        (+(outer_x(y_end) - h.rail_width - h.dovetail_horizontal), y_end),
        (-(outer_x(y_end) - h.rail_width - h.dovetail_horizontal), y_end),
    ]
    p.loft("XY", [(h.floor_z, pts_floor), (h.wall_top_z, pts_roof)], "Dovetail track cut", operation="cut")
    p.cut("XY", h.wall_top_z - 0.1, geo.rounded(pts_roof, 0.0), 20.0, "Track upper clearance")

    # Four angled rounded webbing slots
    slope = cfg.width_delta / h.length
    norm = math.hypot(slope, 1.0)
    ux, uy = slope / norm, 1.0 / norm
    half_straight = (h.slot_length - h.slot_width) / 2.0
    slot_loops = []
    for y_slot in (cfg.lower_slot_center_y, cfg.upper_slot_center_y):
        cx = outer_x(y_slot) - h.slot_outer_offset - (h.slot_width / 2.0)
        for sign in (1.0, -1.0):
            p0 = (sign * (cx - ux * half_straight), y_slot - uy * half_straight)
            p1 = (sign * (cx + ux * half_straight), y_slot + uy * half_straight)
            slot_loops.append(geo.bar([p0, p1], h.slot_width))
    p.cut("XY", -1.0, slot_loops, h.wall_top_z + 4.0, "Webbing slots")

    # Mirrored O-ring anchor bosses (skip bottom Z=0 fillet for clean bed adhesion)
    if o_ring.enabled:
        boss_names = []
        top_z = cfg.harness_o_ring_boss_top_z
        start_y = cfg.harness_o_ring_boss_start_y
        end_y = cfg.harness_o_ring_boss_end_y
        mid_y = cfg.harness_o_ring_boss_center_y
        for side_sign, tag in ((1, "R"), (-1, "L")):
            bname = f"O-ring boss {tag}"
            boss_names.append(bname)
            p.prism("XY", 0.0, _o_ring_boss_loop(cfg, side_sign), top_z, f"O-ring boss {tag}", body=bname)
            if o_ring.fillet_radius > 0:
                ox_m = side_sign * (cfg.outer_x(mid_y) + o_ring.boss_width)
                ox_s = side_sign * (cfg.outer_x(start_y) + o_ring.boss_width)
                ox_e = side_sign * (cfg.outer_x(end_y) + o_ring.boss_width)
                p.fillet(
                    edges=[
                        (ox_m, mid_y, top_z),
                        (ox_s, start_y, top_z / 2.0),
                        (ox_e, end_y, top_z / 2.0),
                    ],
                    radius=o_ring.fillet_radius,
                    name=f"O-ring boss {tag} fillet",
                    body=bname,
                    tangent_chain=False,
                )
        p.combine(p.title, boss_names, operation="join", name="Join O-ring bosses")
        for side_sign, tag in ((1, "R"), (-1, "L")):
            y0, y1 = start_y - 0.25, end_y + 0.25
            p.loft(
                "XZ",
                [
                    (y0, ("loop", _o_ring_groove_loop(cfg, side_sign, y0))),
                    (y1, ("loop", _o_ring_groove_loop(cfg, side_sign, y1))),
                ],
                f"O-ring groove {tag}",
                operation="cut",
            )


def _thumb_latch_side_profile(y_root: float, y_catch: float, y_end: float, *, include_t_anchor: bool):
    """YZ profile (Y, Z) of the push-down cantilever latch + ramped catch + ribbed thumb pad.

    Extruded symmetrically in X across the latch width.
    """
    z_bot = 2.6     # 2.4 mm thick cantilever beam -> 2.6 mm deflection pocket below
    z_floor = 5.0   # flush with track floor
    z_peak = 7.4    # 2.4 mm catch protrusion above track floor
    y_ramp_end = y_catch + 5.2
    y_pad_start = y_ramp_end + 0.8

    pts = []
    if include_t_anchor:
        pts.extend([
            (y_root, 1.6),
            (y_root + 9.2, 1.6),
            (y_root + 9.2, z_bot),
        ])
    else:
        pts.append((y_root, z_bot))

    # Underside of cantilever & gently rounded underside of thumb pad
    pts.extend([
        (y_end - 2.0, z_bot),
        (y_end, z_bot + 1.4),
        (y_end, 6.2),
        # 3 tactile grip ridges on the concave thumb pad (great for slippery hands)
        (y_end - 1.2, 6.6),
        (y_end - 2.2, 5.8),
        (y_end - 3.4, 6.5),
        (y_end - 4.4, 5.7),
        (y_end - 5.6, 6.4),
        (y_end - 6.6, 5.6),
        (y_pad_start, 5.4),
        # Smooth ~28 deg entry ramp up to the catch peak
        (y_ramp_end, z_floor),
        (y_catch + 0.9, z_peak),
        (y_catch, z_peak),
        # Slight 4 deg undercut locking face (pulls tighter under load!)
        (y_catch + 0.15, z_floor),
        # Top of cantilever beam flush with track floor Z = 5.0
        (y_root, z_floor),
    ])
    return geo.rounded(pts, 0.0)


def build_concept_1(cfg: cfg_mod.BuildConfig):
    """Concept 1: Snap-in Replaceable Push-Down Thumb Latch (2-piece, 100% support-free)."""
    L = 128.0
    y_catch = cfg.adapter_end_y + 0.25  # 112.65 mm

    # 1A. Harness plate with T-anchor socket & open cantilever channel
    p = sc.Part("c1_harness", "Harness (snap-in pocket)", "slate")
    _add_sleek_harness_base(p, cfg, L)

    # T-anchor drop-in pocket (Y = 66..76, width 22 mm, Z = 1.5..5.5 -> 1.5 mm solid floor underneath!)
    t_pocket = geo.rect((-11.0, 66.0), (11.0, 76.0), 1.5)
    p.cut("XY", 1.5, [t_pocket], 4.5, "Latch T-anchor pocket")

    # Open through-slot for cantilever beam (width 16.8 mm, Y = 75..129)
    beam_slot = geo.rect((-8.4, 75.0), (8.4, L + 2.0), 0.0)
    p.cut("XY", -1.0, [beam_slot], 7.0, "Cantilever deflection slot")

    # Wider rounded scallop at rear for the 20 mm thumb pad (Y = 117.5..130, width 21.6 mm)
    pad_scallop = geo.rect((-10.8, 117.5), (10.8, L + 5.0), 3.0)
    p.cut("XY", -1.0, [pad_scallop], 12.0, "Rear thumb scallop")

    p.raw("appearance.assign", bodies=[p.title], color=cfg_mod.COLOURS["slate"], name="slate")
    p.save()

    # 1B. Separate snap-in spring latch (prints flat on its side!)
    q = sc.Part("c1_latch", "Snap-in thumb latch", "amber")
    side_prof = _thumb_latch_side_profile(66.3, y_catch, L - 0.8, include_t_anchor=True)
    # Main beam + catch + pad center (16.0 mm wide, X = -8..+8)
    q.prism("YZ", -8.0, side_prof, 16.0, "Latch beam and catch")
    # T-anchor side ears (21.4 mm wide, Y = 66.3..75.5, Z = 1.6..5.0)
    t_ears = geo.rect((-10.7, 66.3), (10.7, 75.5), 1.2)
    q.prism("XY", 1.6, t_ears, 3.4, "T-anchor wings")
    # Wider 20 mm contoured thumb pad wings (Y = 118.6..127.2, Z = 2.6..6.2)
    pad_wings = geo.rect((-10.0, 118.6), (10.0, L - 0.8), 2.5)
    q.prism("XY", 2.6, pad_wings, 3.2, "Thumb pad wings")
    q.raw("appearance.assign", bodies=[q.title], color=cfg_mod.COLOURS["amber"], name="amber")
    q.save()

    _run_sc(WORK / "c1_harness.json", WORK / "c1_harness.solidcraft")
    _run_sc(WORK / "c1_latch.json", WORK / "c1_latch.solidcraft")

    # Assembled empty (harness + latch seated)
    _make_asm("c1_empty", [
        ("c1_harness", WORK / "c1_harness.solidcraft", [0, 0, 0]),
        ("c1_latch", WORK / "c1_latch.solidcraft", [0, 0, 0]),
    ])
    # Exploded drop-in view (latch lifted +14 mm above pocket)
    _make_asm("c1_exploded", [
        ("c1_harness", WORK / "c1_harness.solidcraft", [0, 0, 0]),
        ("c1_latch", WORK / "c1_latch.solidcraft", [0, 0, 14.0]),
    ])
    # Assembled with clincher seated
    _make_asm("c1_assembled", [
        ("c1_harness", WORK / "c1_harness.solidcraft", [0, 0, 0]),
        ("c1_latch", WORK / "c1_latch.solidcraft", [0, 0, 0]),
        ("clincher_bottom_cradle", REPO / "solidcraft" / "clincher_bottom_cradle.solidcraft", [0, 0, cfg.harness.floor_z]),
        ("clincher_top_lock", REPO / "solidcraft" / "clincher_top_lock.solidcraft", [0, 0, cfg.harness.floor_z]),
    ])


def build_concept_2(cfg: cfg_mod.BuildConfig):
    """Concept 2: One-Piece Print-in-Place Push-Down Thumb Latch (monolithic)."""
    L = 128.0
    y_catch = cfg.adapter_end_y + 0.25

    p = sc.Part("c2_harness", "Monolithic latch harness", "slate")
    _add_sleek_harness_base(p, cfg, L)

    # Clear the latch zone (Y = 74..130) completely, then join the integral cantilever tongue
    beam_cut = geo.rect((-9.2, 74.0), (9.2, L + 4.0), 0.0)
    p.cut("XY", -1.0, [beam_cut], 7.0, "Cantilever U-slot")
    pad_scallop = geo.rect((-11.2, 117.5), (11.2, L + 5.0), 3.0)
    p.cut("XY", -1.0, [pad_scallop], 12.0, "Rear thumb scallop")

    # Integral cantilever beam (overlaps root at Y = 72..74 into solid 5 mm floor)
    side_prof = _thumb_latch_side_profile(72.0, y_catch, L - 0.8, include_t_anchor=False)
    p.prism("YZ", -8.0, side_prof, 16.0, "Integral cantilever latch")
    pad_wings = geo.rect((-10.0, 118.6), (10.0, L - 0.8), 2.5)
    p.prism("XY", 2.6, pad_wings, 3.2, "Integral thumb pad wings")

    p.raw("appearance.assign", bodies=[p.title], color=cfg_mod.COLOURS["slate"], name="slate")
    p.save()
    _run_sc(WORK / "c2_harness.json", WORK / "c2_harness.solidcraft")

    _make_asm("c2_assembled", [
        ("c2_harness", WORK / "c2_harness.solidcraft", [0, 0, 0]),
        ("clincher_bottom_cradle", REPO / "solidcraft" / "clincher_bottom_cradle.solidcraft", [0, 0, cfg.harness.floor_z]),
        ("clincher_top_lock", REPO / "solidcraft" / "clincher_top_lock.solidcraft", [0, 0, cfg.harness.floor_z]),
    ])


def build_concept_3(cfg: cfg_mod.BuildConfig):
    """Concept 3: Dual Side-Squeeze Seesaw Rail Latch (monolithic, solid Z=0 track floor, support-free).

    Each rear corner (Y = 111..128) is a true seesaw rocker pivoted on a 2.8 mm flexure hinge at Y = 118.5:
      - Squeeze the curved rear side wings INWARD (Y = 120..128) into the 2.6 mm rear gap ->
      - The front ramped teeth (Y = 112.6..117.2) swing OUTWARD clear of the adapter!
    """
    h = cfg.harness
    L = 128.0
    y_catch = cfg.adapter_end_y + 0.25  # 112.65 mm

    def outer_x(y: float) -> float:
        return (h.bottom_width / 2.0) + (cfg.width_delta * (y / h.length))

    def floor_x(y: float) -> float:
        return outer_x(y) - h.rail_width

    def roof_x(y: float) -> float:
        return floor_x(y) - h.dovetail_horizontal

    p = sc.Part("c3_harness", "Side-squeeze latch harness", "slate")
    _add_sleek_harness_base(p, cfg, L)

    # Carve true seesaw rocker channels on left & right rear rails (Y = 110..128)
    for side_sign, tag in ((1, "R"), (-1, "L")):
        def sx(x: float) -> float:
            return side_sign * x

        # 1. Cut away the outer rear corner (Y = 110.5..130, X >= floor_x(y) + 0.2) to create clean clearance
        #    for the seesaw rocker (leaving the Z=0 track floor 100% solid inside X <= floor_x!)
        clear_pts = [
            (sx(floor_x(110.5) + 0.2), 110.5),
            (sx(outer_x(110.5) + 4.0), 110.5),
            (sx(outer_x(L + 2.0) + 4.0), L + 2.0),
            (sx(floor_x(L + 2.0) + 0.2), L + 2.0),
        ]
        if side_sign < 0:
            clear_pts = list(reversed(clear_pts))
        p.cut("XY", -0.5, [geo.rounded(clear_pts, 0.8)], h.wall_top_z + 2.0, f"Seesaw pocket {tag}")

        # Also trim the overhanging dovetail lip from Y = 111.0..130 so the rocker tooth replaces it cleanly
        lip_pts = [
            (sx(roof_x(111.0) - 0.2), 111.0),
            (sx(floor_x(111.0) + 1.0), 111.0),
            (sx(floor_x(L + 2.0) + 1.0), L + 2.0),
            (sx(roof_x(L + 2.0) - 0.2), L + 2.0),
        ]
        if side_sign < 0:
            lip_pts = list(reversed(lip_pts))
        p.cut("XY", h.floor_z + 0.1, [geo.rounded(lip_pts, 0.3)], h.wall_top_z + 2.0, f"Trim rear lip {tag}")

        # 2. Flexure pivot bridge connecting main harness floor_x to the seesaw bar at Y = 117.6..120.2
        piv_pts = [
            (sx(floor_x(117.6) - 1.2), 117.6),
            (sx(floor_x(117.6) + 3.8), 117.6),
            (sx(floor_x(120.2) + 3.8), 120.2),
            (sx(floor_x(120.2) - 1.2), 120.2),
        ]
        if side_sign < 0:
            piv_pts = list(reversed(piv_pts))
        p.prism("XY", 0.0, geo.rounded(piv_pts, 0.4), h.wall_top_z - 0.5, f"Seesaw pivot {tag}")

        # 3. Seesaw rocker beam (Y = 112.6..128.0) sitting 2.6 mm outside floor_x so rear pad can squeeze INWARD!
        #    Includes contoured wider rear squeeze wing (Y = 120.5..127.8)
        x_in_f = floor_x(112.6) + 2.6
        x_in_r = floor_x(127.8) + 2.6
        x_out_f = outer_x(112.6) - 0.4
        x_out_m = outer_x(119.5) - 0.2
        x_out_w1 = outer_x(120.8) + 3.2
        x_out_w2 = outer_x(126.8) + 3.2
        arm_pts = [
            (sx(x_in_f), 112.6),
            (sx(x_out_f), 112.6),
            (sx(x_out_m), 119.5),
            (sx(x_out_w1), 120.8),
            (sx(x_out_w2), 126.8),
            (sx(x_in_r + 1.5), 127.8),
            (sx(x_in_r), 127.8),
        ]
        if side_sign < 0:
            arm_pts = list(reversed(arm_pts))
        p.prism("XY", 0.0, geo.rounded(arm_pts, 1.0), h.wall_top_z - 0.5, f"Seesaw arm {tag}")

        # 4. Inward-facing ramped locking tooth attached DIRECTLY to the front of the seesaw arm (Y = 112.65..117.4)
        #    Sits at Z = floor_z + 0.3 .. wall_top_z - 0.5 so it floats cleanly above the solid Z=0..5 floor!
        rx_c = roof_x(y_catch)
        rx_r = roof_x(y_catch + 4.8)
        tooth_pts = [
            (sx(x_in_f + 1.2), y_catch),
            (sx(rx_c - 2.6), y_catch),           # vertical locking wall behind adapter_end_y
            (sx(rx_c - 2.6), y_catch + 1.0),     # tooth crest
            (sx(rx_r + 1.5), y_catch + 4.8),     # 35 deg entry ramp
            (sx(x_in_f + 1.2), y_catch + 4.8),
        ]
        if side_sign < 0:
            tooth_pts = list(reversed(tooth_pts))
        p.prism("XY", h.floor_z + 0.3, geo.rounded(tooth_pts, 0.25), h.wall_top_z - h.floor_z - 0.8,
                f"Seesaw tooth {tag}")

    p.raw("appearance.assign", bodies=[p.title], color=cfg_mod.COLOURS["slate"], name="slate")
    p.save()
    _run_sc(WORK / "c3_harness.json", WORK / "c3_harness.solidcraft")

    _make_asm("c3_assembled", [
        ("c3_harness", WORK / "c3_harness.solidcraft", [0, 0, 0]),
        ("clincher_bottom_cradle", REPO / "solidcraft" / "clincher_bottom_cradle.solidcraft", [0, 0, cfg.harness.floor_z]),
        ("clincher_top_lock", REPO / "solidcraft" / "clincher_top_lock.solidcraft", [0, 0, cfg.harness.floor_z]),
    ])


def _make_asm(name: str, items: list[tuple[str, Path, list[float]]]):
    cmds = []
    for occ, path, tr in items:
        cmds.append({
            "command": "component.insert_design",
            "params": {"path": str(path), "name": occ, "parent": "root"},
        })
        if any(abs(v) > 1e-9 for v in tr):
            cmds.append({
                "command": "occurrence.move",
                "params": {"occurrence": occ, "translate": tr},
            })
    script = WORK / f"{name}.json"
    script.write_text(json.dumps({"commands": cmds}, indent=1), encoding="utf-8")
    _run_sc(script, WORK / f"{name}.solidcraft")


def compose_sheet(title: str, subtitle: str, panels: list[tuple[str, Path]], out_path: Path):
    """Compose 4 rendered panels into a labeled 2x2 comparison sheet."""
    pw, ph = 960, 720
    pad = 24
    header_h = 86
    caption_h = 36
    w = pad * 3 + pw * 2
    h = header_h + pad * 2 + (ph + caption_h) * 2 + pad

    canvas = Image.new("RGB", (w, h), (246, 248, 251))
    draw = ImageDraw.Draw(canvas)

    font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
    font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    font_cap = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 19)

    draw.rectangle([0, 0, w, header_h], fill=(32, 43, 56))
    draw.text((pad, 14), title, fill=(255, 255, 255), font=font_title)
    draw.text((pad, 52), subtitle, fill=(195, 210, 224), font=font_sub)

    for idx, (label, img_path) in enumerate(panels):
        row, col = divmod(idx, 2)
        x0 = pad + col * (pw + pad)
        y0 = header_h + pad + row * (ph + caption_h + pad)
        im = Image.open(img_path).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
        # Subtle card border
        draw.rectangle([x0 - 2, y0 - 2, x0 + pw + 2, y0 + ph + caption_h + 2],
                       fill=(255, 255, 255), outline=(205, 214, 224), width=2)
        canvas.paste(im, (x0, y0))
        draw.rectangle([x0, y0 + ph, x0 + pw, y0 + ph + caption_h], fill=(236, 240, 245))
        draw.text((x0 + 14, y0 + ph + 7), label, fill=(28, 40, 54), font=font_cap)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    print(f"wrote {out_path}")


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)

    cfg = cfg_mod.load_build_config()
    sc.reset()
    sc.start(str(WORK), cfg_mod.COLOURS)

    print("Building Concept 1 (Snap-in Replaceable Push-Down Thumb Latch)...")
    build_concept_1(cfg)
    print("Building Concept 2 (One-Piece Print-in-Place Push-Down Thumb Latch)...")
    build_concept_2(cfg)
    print("Building Concept 3 (Dual Side-Squeeze Seesaw Rail Latch)...")
    build_concept_3(cfg)

    print("Rendering multi-view snapshots...")
    # Concept 1 views
    _snapshot(WORK / "c1_assembled.solidcraft", WORK / "c1_v1.png",
              {"target": [0, 68, 22], "yaw": 2.45, "pitch": 0.42, "distance": 210})
    _snapshot(WORK / "c1_empty.solidcraft", WORK / "c1_v2.png",
              {"target": [0, 108, 6], "yaw": 2.55, "pitch": 0.55, "distance": 105})
    _snapshot(WORK / "c1_exploded.solidcraft", WORK / "c1_v3.png",
              {"target": [0, 96, 12], "yaw": 2.40, "pitch": 0.44, "distance": 135})
    _snapshot(WORK / "c1_assembled.solidcraft", WORK / "c1_v4.png",
              {"target": [0, 98, 12], "yaw": -1.52, "pitch": 0.14, "distance": 115},
              section="x=0")

    compose_sheet(
        "Concept 1: Snap-In Replaceable Push-Down Thumb Latch (Recommended)",
        "Flush 10 mm harness (no rear bosses) • 100% support-free • 2 g swappable latch printed on its side (soft / medium / firm)",
        [
            ("1. Assembled rear-3/4 view (flush rear, zero clincher clash)", WORK / "c1_v1.png"),
            ("2. Rear thumb-pad & 28° entry-ramp close-up (slippery-hand ribs)", WORK / "c1_v2.png"),
            ("3. Exploded drop-in view (T-anchor locks captive under adapter)", WORK / "c1_v3.png"),
            ("4. Centerline cutaway (X=0): cantilever, 2.6 mm pocket & catch", WORK / "c1_v4.png"),
        ],
        OUT / "concept_1_snap_in_latch.png",
    )

    # Concept 2 views
    _snapshot(WORK / "c2_assembled.solidcraft", WORK / "c2_v1.png",
              {"target": [0, 68, 22], "yaw": 2.45, "pitch": 0.42, "distance": 210})
    _snapshot(WORK / "c2_harness.solidcraft", WORK / "c2_v2.png",
              {"target": [0, 108, 6], "yaw": 2.55, "pitch": 0.55, "distance": 105})
    _snapshot(WORK / "c2_harness.solidcraft", WORK / "c2_v3.png",
              {"target": [0, 96, 2], "yaw": 2.45, "pitch": -0.58, "distance": 135})
    _snapshot(WORK / "c2_assembled.solidcraft", WORK / "c2_v4.png",
              {"target": [0, 98, 12], "yaw": -1.52, "pitch": 0.14, "distance": 115},
              section="x=0")

    compose_sheet(
        "Concept 2: One-Piece Print-in-Place Push-Down Thumb Latch",
        "Monolithic harness plate (zero assembly) • Flush 10 mm rear • Small breakaway support under 2.6 mm floor recess",
        [
            ("1. Assembled rear-3/4 view (flush rear, zero clincher clash)", WORK / "c2_v1.png"),
            ("2. Rear thumb-pad & ramped catch close-up (same ergonomics)", WORK / "c2_v2.png"),
            ("3. Underside view (Z=0): 2.6 mm deflection pocket bridged by rails", WORK / "c2_v3.png"),
            ("4. Centerline cutaway (X=0): integral 2.4 mm cantilever beam", WORK / "c2_v4.png"),
        ],
        OUT / "concept_2_one_piece_latch.png",
    )

    # Concept 3 views
    _snapshot(WORK / "c3_assembled.solidcraft", WORK / "c3_v1.png",
              {"target": [0, 68, 22], "yaw": 2.45, "pitch": 0.42, "distance": 215})
    _snapshot(WORK / "c3_harness.solidcraft", WORK / "c3_v2.png",
              {"target": [0, 110, 6], "yaw": 2.55, "pitch": 0.52, "distance": 115})
    _snapshot(WORK / "c3_harness.solidcraft", WORK / "c3_v3.png",
              {"target": [0, 105, 5], "yaw": 3.14, "pitch": 1.48, "distance": 120})
    _snapshot(WORK / "c3_assembled.solidcraft", WORK / "c3_v4.png",
              {"target": [0, 114, 10], "yaw": 2.75, "pitch": 0.46, "distance": 105},
              body_overrides=["Clincher top lock:opacity=0.6,color=#2f7d86"])

    compose_sheet(
        "Concept 3: Dual Side-Squeeze Seesaw Rail Latch",
        "Monolithic • 100% solid Z=0 underside (support-free) • Squeeze curved rear side wings inward to swing teeth outward",
        [
            ("1. Assembled rear-3/4 view (flush rear, contoured side wings)", WORK / "c3_v1.png"),
            ("2. Rear close-up: ramped side teeth & curved squeeze pads", WORK / "c3_v2.png"),
            ("3. Top-down plan view: seesaw pivot bridges & flex slots", WORK / "c3_v3.png"),
            ("4. Translucent clincher seated behind twin locking teeth", WORK / "c3_v4.png"),
        ],
        OUT / "concept_3_side_squeeze_latch.png",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
