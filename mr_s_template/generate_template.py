#!/usr/bin/env python3
"""Generate the Royal Guard marking template as a SolidCraft JSON script.

Shape: the SOLID-line portion of Aaron's hand sketch (2026-11-05).
The dashed rectangle in the sketch is NOT modelled -- it is the rest
of the original piece, not this template.

Orientation (this is the correction to the photo): the uploaded photo
is rotated 90 deg clockwise from the sketch's own orientation. Rotate
it 90 deg counter-clockwise and the handwriting reads upright. In
that orientation the part is a symmetric octagon, wider at the top
than at the bottom, with the bottom edge at the bottom.

Datums in the model (SolidCraft, mm; origin = centre of the bottom
edge, X right, Y up from the bottom edge, Z 0..thickness):
  * Bottom edge: y = 0, 2 5/8 in long.
  * Top edge:    y = overall height, derived, 4.621 in long.
  * Left/right are mirror images about x = 0.

Dimensions -- provenance in brackets; see README.md for the full
reading of the sketch. All inch values are converted at 25.4 mm/in.
  * bottom_w      2 5/8 in  [sketch, dimensioned]
  * chamfer_len   3/4 in    [sketch, dimensioned, left side]
  * long_edge_len 2 1/4 in  [sketch, dimensioned, left side]
  * vert_seg      5/8 in    [sketch, dimensioned, left side]
  * thickness     1/8 in    [Aaron, in the message]
  * hole_d        1/16 in   [Aaron, in the message]
  * long_angle    12 deg from vertical [SKETCH-MEASURED, see below]
  * top hole: 3/4 in PERPENDICULAR from the long (2 1/4 in) edge,
    1 5/8 in from the bottom [Aaron, corrected 2026-11-05 — see
    "Hole datums" below; the first build read it as 3/4 in
    horizontal from the leftmost edge, which put the hole 0.504 in
    perpendicular from the edge instead]
  * lower hole: 1/2 in from the 2 1/4 in line, 7/8 in from the bottom
    [Aaron]

Long-edge angle: the sketch does not dimension any angle. Measured
from the photo (red-ink line fits, rotated to the correct
orientation): left long edge 9.7 deg from vertical, right long edge
~18 deg -- the difference is photo perspective, the part is drawn
symmetric. Adopted symmetric 12 deg from vertical. With that angle
the drawn top/bottom width ratio (1.78 in pixels) is reproduced
(1.76 in the model) and every dimensioned edge length is exact.
The angle is a single parameter at the top of this file; change it
and re-run to regenerate everything. The top width and overall
height are DERIVED from it, not driving dimensions.

Chamfers: 45 deg, from the drawing (right chamfer fits at ~43-47
deg). A 45 deg chamfer of 3/4 in projects 0.530 in horizontally
and vertically.

Hole datums -- both holes are now defined the same way, by
perpendicular distance from the long-edge line at a stated height
above the bottom edge. This is Aaron's correction of 2026-11-05:
  * TOP hole: "3/4 in from the left" is 3/4 in PERPENDICULAR from
    the long (slanted) edge, with y = 1 5/8 in above the bottom
    edge. The centre is the intersection of the horizontal line
    y = 1 5/8 in with the line parallel to the long edge at
    3/4 in perpendicular distance, inside the part. That gives
    x = -1.308 in from centre (33.23 mm), i.e. 1.003 in from the
    leftmost extent -- NOT 3/4 in horizontal from the leftmost
    extent, which was the first build's reading and put the hole
    at x = -1.561 in. If this ever needs reverting, the change is
    one number: TOP_HOLE_FROM_EDGE.
  * LOWER hole: "1/2 in from the line" is a PERPENDICULAR
    distance from the long-edge line, with y = 7/8 in above the
    bottom edge, computed the same way.
  * Both holes are mirrored about x = 0 on the right side.
  * The red dots in the photo are NOT at these exact positions --
    they identify which mark is which. Aaron's text governs.

Run:
  python3 generate_template.py        # writes template.json
  solidcraft-cli run template.json --out template.step \
      --out template.stl --save template.solidcraft
"""
import json
import math
import os

OUT = os.path.dirname(os.path.abspath(__file__))
IN = 25.4  # mm per inch

# ------------------------------------------------------------ inputs (inches)
BOTTOM_W = 2.625    # 2 5/8 in, sketch
CHAMFER = 0.75      # 3/4 in, sketch
LONG_EDGE = 2.25    # 2 1/4 in, sketch
VERT_SEG = 0.625    # 5/8 in, sketch
THICKNESS = 0.125   # 1/8 in, Aaron
HOLE_D = 0.0625     # 1/16 in, Aaron
LONG_ANGLE_DEG = 12.0  # from vertical, sketch-measured, symmetric
TOP_HOLE_FROM_EDGE = 0.75   # 3/4 in perpendicular from long edge, Aaron (corrected 2026-11-05)
TOP_HOLE_FROM_BOTTOM = 1.625  # 1 5/8 in, Aaron
LOW_HOLE_FROM_BOTTOM = 0.875  # 7/8 in, Aaron
LOW_HOLE_FROM_EDGE = 0.5      # 1/2 in, perpendicular, Aaron


def mm(inches):
    return round(inches * IN, 3)


def r2(p):
    return [round(p[0], 3), round(p[1], 3)]


def cmd(command, **params):
    return {"command": command, "params": params}


def param(name, expr_mm, comment):
    return cmd("parameters.add", name=name, expression=str(expr_mm),
               unit="mm", comment=comment)


# ------------------------------------------------------------ derived geometry (inches)
ang = math.radians(LONG_ANGLE_DEG)
ch_proj = CHAMFER * math.cos(math.radians(45.0))  # 0.530 in, horiz = vert
long_h = LONG_EDGE * math.sin(ang)   # 0.468 in
long_v = LONG_EDGE * math.cos(ang)   # 2.201 in
top_w = BOTTOM_W + 2 * (long_h + ch_proj)      # 4.621 in, derived
height = VERT_SEG + long_v + ch_proj           # 3.356 in, derived
half_top, half_bot = top_w / 2, BOTTOM_W / 2

# Vertices, origin at bottom-edge centre, y up. Clockwise from TL.
VERTICES_IN = [
    (-half_top, height),                    # TL top-left
    (-half_top, height - VERT_SEG),         # UL upper-left kink
    (-half_top + long_h, ch_proj),          # LL lower-left kink
    (-half_bot, 0.0),                       # BL bottom-left
    (half_bot, 0.0),                        # BR bottom-right
    (half_top - long_h, ch_proj),           # LR lower-right kink
    (half_top, height - VERT_SEG),          # UR upper-right kink
    (half_top, height),                     # TR top-right
]
VERTICES = [r2((x * IN, y * IN)) for x, y in VERTICES_IN]

# Holes (inches, origin bottom-centre). Both are the intersection
# of a horizontal line at the stated height with the line parallel
# to the long edge at the stated perpendicular distance, inside.
ll = VERTICES_IN[2]
ul = VERTICES_IN[1]
ux, uy = (ul[0] - ll[0]) / LONG_EDGE, (ul[1] - ll[1]) / LONG_EDGE


def hole_x_at(y, perp):
    return (perp + (y - ll[1]) * ux) / uy + ll[0]


top_x = hole_x_at(TOP_HOLE_FROM_BOTTOM, TOP_HOLE_FROM_EDGE)
top_y = TOP_HOLE_FROM_BOTTOM
low_x = hole_x_at(LOW_HOLE_FROM_BOTTOM, LOW_HOLE_FROM_EDGE)
low_y = LOW_HOLE_FROM_BOTTOM
HOLES_IN = [
    (top_x, top_y), (-top_x, top_y),
    (low_x, low_y), (-low_x, low_y),
]
HOLES = [r2((x * IN, y * IN)) for x, y in HOLES_IN]


def main():
    # Sanity checks: every dimensioned edge must come out exact.
    order = list(range(8))
    for i in range(8):
        a, b = VERTICES_IN[i], VERTICES_IN[(i + 1) % 8]
        print(f"edge {i}: {math.hypot(b[0]-a[0], b[1]-a[1]):.4f} in")
    print(f"top width {top_w:.4f} in ({mm(top_w)} mm), "
          f"height {height:.4f} in ({mm(height)} mm)")
    for name, (x, y) in zip(
            ["top-left", "top-right", "lower-left", "lower-right"],
            HOLES_IN):
        print(f"hole {name}: ({x:.4f}, {y:.4f}) in "
              f"({x*IN:.2f}, {y*IN:.2f}) mm from bottom centre")

    cmds = [
        param("thickness", mm(THICKNESS), "Template thickness, 1/8 in (Aaron)"),
        param("bottom_w", mm(BOTTOM_W), "Bottom edge, 2 5/8 in (sketch)"),
        param("top_w", mm(top_w), "Top edge, derived 4.621 in (bottom + 2x long-edge + chamfer projections)"),
        param("overall_h", mm(height), "Overall height, derived 3.356 in"),
        param("vert_seg", mm(VERT_SEG), "Upper vertical segment, 5/8 in (sketch)"),
        param("long_edge_len", mm(LONG_EDGE), "Long slanted edge, 2 1/4 in (sketch)"),
        param("chamfer_len", mm(CHAMFER), "Lower chamfer, 3/4 in (sketch), at 45 deg"),
        param("long_angle_deg", LONG_ANGLE_DEG, "Long edge angle from vertical, deg (sketch-measured, symmetric; see generator)"),
        param("hole_d", mm(HOLE_D), "Marking hole diameter, 1/16 in (Aaron)"),
        param("hole_top_x", abs(mm(top_x)), "Top hole |x| from centre, 3/4 in perpendicular from long edge (Aaron, corrected 2026-11-05)"),
        param("hole_top_y", mm(top_y), "Top hole y above bottom edge, 1 5/8 in (Aaron)"),
        param("hole_low_x", abs(mm(low_x)), "Lower hole |x| from centre, 1/2 in perpendicular from long edge (Aaron)"),
        param("hole_low_y", mm(low_y), "Lower hole y above bottom edge, 7/8 in (Aaron)"),
        cmd("sketch.create", name="sk_outline", plane="XY"),
        cmd("sketch.line", points=VERTICES, closed=True),
        cmd("sketch.finish"),
        cmd("solid.extrude", operation="new", distance="thickness",
            name="Template plate"),
        cmd("sketch.create", name="sk_holes", plane="XY"),
        *[cmd("sketch.circle.center", center=h, diameter=mm(HOLE_D))
          for h in HOLES],
        cmd("sketch.finish"),
        cmd("solid.extrude", operation="cut", through_all=True,
            direction="positive", name="Marking holes"),
        cmd("timeline.group",
            features=["sk_outline", "Template plate",
                      "sk_holes", "Marking holes"],
            name="Template"),
    ]
    path = os.path.join(OUT, "template.json")
    with open(path, "w") as f:
        json.dump({"commands": cmds}, f, indent=2)
    print(f"wrote {path} ({len(cmds)} commands)")


if __name__ == "__main__":
    main()
