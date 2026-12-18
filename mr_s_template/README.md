# Marking template — solid-line part from Aaron's sketch (2026-11-05)

A flat 1/8" thick template to lay on another piece and mark through
the four holes. Only the **solid-line** outline from the sketch is
modelled. The dashed rectangle in the sketch is **not** modelled —
it is the rest of the original piece, not this template.

## Orientation — read this first

The uploaded photo is rotated 90° clockwise from the sketch's own
orientation. Rotate it 90° counter-clockwise and the handwriting
reads upright (`sketch_rotated_correct.jpg` in this folder is that
version). In that orientation the part is a symmetric octagon, wide
at the top, narrow at the bottom. The model uses that orientation:
bottom edge at the bottom, top edge at the top.

## Shape

Symmetric about the vertical centreline. Origin = centre of the
bottom edge, X right, Y up from the bottom edge, Z 0..thickness.

| Edge | Length | Notes |
|---|---|---|
| Top | 4.621 in (117.38 mm) | Derived, not dimensioned in the sketch |
| Upper verticals (left + right) | 5/8 in (15.88 mm) each | Sketch, dimensioned |
| Long slanted edges (left + right) | 2 1/4 in (57.15 mm) each | Sketch, dimensioned |
| Lower chamfers (left + right) | 3/4 in (19.05 mm) each | Sketch, dimensioned, at 45° |
| Bottom | 2 5/8 in (66.68 mm) | Sketch, dimensioned |

Overall: 4.621 in wide × 3.356 in tall (117.38 × 85.25 mm),
1/8 in (3.175 mm) thick.

**The one angle the sketch does not give:** the long edges lean
12° from vertical (adopted, symmetric). Measured from the photo:
left long edge 9.7° from vertical, right edge ~18° — the difference
is photo perspective; the part is drawn symmetric. With 12° the
drawn top/bottom width ratio (1.78 in pixels) is reproduced (1.76
in the model) and every dimensioned edge length is exact. It is a
single parameter (`LONG_ANGLE_DEG`) in `generate_template.py`;
change it and re-run to regenerate. Top width and overall height
are derived from it.

## Holes — four, Ø 1/16 in (1.59 mm), through

Mirrored left/right. Centres, from the bottom-centre origin:

| Hole | X | Y above bottom |
|---|---|---|
| Top left | −33.24 mm (−1.309 in) | 41.28 mm (1 5/8 in) |
| Top right | +33.24 mm | 41.28 mm |
| Lower left | −35.69 mm (−1.405 in) | 22.23 mm (7/8 in) |
| Lower right | +35.69 mm | 22.23 mm |

How those were read from Aaron's text:

- **Top hole (corrected 2026-11-05):** 3/4 in **perpendicular**
  from the long (slanted) edge, with Y = 1 5/8 in above the
  bottom. The centre is the intersection of the horizontal line
  Y = 1 5/8 in with the line parallel to the long edge at 3/4 in
  perpendicular distance, inside the part. That puts it at
  X = ±1.309 in from centre (1.003 in from the leftmost extent).
  The first build read "3/4 in from the left" as horizontal from
  the leftmost edge (X = ±1.561 in); Aaron corrected that, and
  the model was regenerated with the perpendicular reading.
  Note the visible consequence: the top holes are now slightly
  *inboard* of the lower holes (top |X| 33.24 mm vs lower 35.69 mm).
- **Lower hole:** "1/2 in from the line that is 2 1/4 in long"
  = perpendicular distance from that slanted line, with
  Y = 7/8 in above the bottom. The centre is the intersection
  of the horizontal line Y = 7/8 in with the line parallel to
  the long edge at 1/2 in perpendicular distance, inside the part.
- **The red dots in the photo are not at these exact positions.**
  They identify which mark is which. Aaron's text governs, not
  the dot positions in the photo (the upper dot as drawn is
  ~2.7 in from the bottom, not 1 5/8 in; the lower dot is ~0.77 in
  from the long edge, not 1/2 in).

## Files

| File | Purpose |
|---|---|
| `template.solidcraft` | Native SolidCraft file — the deliverable. Open it in SolidCraft; the feature tree is `Template` (outline sketch → Template plate extrude → holes sketch → Marking holes cut). |
| `template.json` | The SolidCraft script (JSON command list) that built it. Re-run to regenerate. |
| `generate_template.py` | Parametric generator for `template.json`. All dimensions in inches at the top, converted to mm. This is the file to edit if the angle, a hole datum, or any dimension changes. |
| `template.step` | STEP export (for other CAD / slicers). |
| `template.stl` | STL, in print orientation (flat, no rotation needed). |
| `template_top.png` / `template_iso.png` | Top and isometric renders from SolidCraft. Check the outline and hole pattern against the sketch here. |
| `sketch_original.jpg` | Aaron's sketch as uploaded (rotated 90° clockwise from upright). |
| `sketch_rotated_correct.jpg` | Same sketch rotated 90° counter-clockwise so the writing reads upright. Use this one to check the model. |

Regenerate:
```
python3 generate_template.py
solidcraft-cli run template.json --out template.step --out template.stl --save template.solidcraft
```

## Verification (2026-11-05, CAD only — no test print yet)

- Bounding box: X −58.69..58.69 mm, Y 0..85.25 mm, Z 0..3.18 mm — matches the derived outline exactly.
- Edge lengths from the generated solid: 5/8, 2 1/4, 3/4, 2 5/8 in all exact to 4 decimal places; top edge 4.621 in.
- Hole cylinders from the STEP: radius 0.794 mm (Ø 1.588 mm) at (±33.24, 41.27) and (±35.69, 22.22) mm — as specified after the 2026-11-05 correction (top holes were at ±39.64 mm in the first build). Perpendicular distances from the long edge, checked from the STEP: top 0.750 in, lower 0.500 in.
- Volume 28,044 mm³, matching a hand shoelace calculation from the vertices to the cubic millimetre.
- STL manifold: 532 triangles, 0 non-manifold edges.
- The SolidCraft probe that validated the workflow (`sketch.line`
  closed + circles + cut through_all) is not included; the real
  build is the files above.

## Printing / using it

- Print flat, as exported. PLA or PETG; no supports, no brim
  needed. 0.2 mm layers is fine for a marking template.
- Lay the template on the piece to be marked, align its bottom
  and top edges with the corresponding edges of the piece, and
  mark through the holes with a 1/16 in drill, awl, or fine pen.
  If a hole prints tight, clear it with a 1/16 in drill bit by
  hand — do not enlarge it in the slicer.
- The four holes are already mirrored in the model; do not flip
  the template to get the right-hand marks.
