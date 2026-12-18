# Quick-Change Design Notes & Latch Architecture

This document records the mechanical architecture, clearance budget, compliant-latch beam math, DFM decisions, and alternative latch concepts evaluated for the Quick-Change harness and adapter system.

---

## 1. Tapered Dovetail & Clearance Budget

The harness plate (`128.0 mm` long, tapering from `60.0 mm` front width to `80.0 mm` rear width, `10.0 mm` flush wall height) carries an internal **45° tapered dovetail track** (`floor_z = 5.0 mm`, `wall_top_z = 10.0 mm`, `dovetail_horizontal = 5.0 mm`, `track_start_y = 7.5 mm`):

- **Self-centering wedge engagement:** Because both rails taper outward toward the open rear (`+Y`), sliding any adapter (`clincher_bottom_cradle`, `clincher_top_lock`, or `vac_u_lock_adapter`) forward seats it progressively into zero play at `Y = 7.5 mm` while loosening immediately upon retraction.
- **Lateral clearance (`side_clearance = 0.20 mm` per side):** Tunable via `fits.json` after printing Plate 1 (`fit_test_track` + three notched slider keys at `0.15 / 0.20 / 0.25 mm`).
- **Vertical clearance (`z_clearance = 0.10 mm`):** Applied to both `vac_u_lock_adapter` and the split clinchers (`adapter.z_clearance`), keeping a `0.10 mm` sliding gap both beneath the harness dovetail roof (`Z = 10.0`) and beneath the clincher's overhanging organic buttress skirt.
- **Area-balanced clincher split:** By default, `toy_center_y` and `split_y` (`~65.08 mm`) sit at the area-balanced midpoint of the tapered adapter footprint (`Y = 7.5 .. 112.4 mm`) so both clincher halves share equal dovetail bearing area.
- **Printability & DFM:**
  - The 45° dovetail overhangs print cleanly without support.
  - The rear retaining bosses (`15 mm` tall in the original metal-pin design) were eliminated in favor of the flush `10 mm` rear silhouette — removing both the mechanical hardware look and the rear-boss slide-out clash with `clincher_top_lock` and `clincher_bottom_cradle`.
  - O-ring anchor bosses keep top and vertical `R = 2.0 mm` fillets while omitting the bed-level `Z = 0` bottom fillet (which previously created an `89°` first-layer overhang) and offsetting `top_z` `0.05 mm` below the harness top-fillet tangent seam (`top_z_offset = -2.05 mm`).

---

## 2. Selected Retaining Mechanism: Concept 2 — One-Piece Print-in-Place Push-Down Thumb Latch

![Concept 2 multi-view](../snapshots/concepts/concept_2_one_piece_latch.png)

### Goals
- Replace the metal push-button ball-detent pin and raised `15 mm` rear pin bosses with a sleek, non-mechanical, integrated silhouette.
- **One-handed auto-click insertion:** Slide any adapter in; a smooth `28°` entry ramp deflects the catch downward and clicks cleanly behind the adapter's vertical rear face (`Y = 112.4 mm`).
- **Slippery-hand release:** Release uses **straight-down thumb pressure** on a wide (`20 mm`) ribbed pad recessed in the rear scallop — no pinching, fingernails, or friction grip required.
- **Positive pull-out retention:** The locking catch face (`Y = 112.65 mm`) carries a subtle `~4°` undercut (`undercut_x = 0.15 mm`), putting pull-out loads into axial compression along the cantilever rather than camming the latch open.

### PLA Compliant-Beam Mechanics
PLA is stiff ($E \approx 3.2\text{ GPa}$), has modest elastic strain before yield ($\sim 1.5\text{–}2\%$), and creeps if held under constant deflection. Concept 2 avoids both snapping and creep through three deliberate design choices:

1. **Zero resting preload:** When an adapter is fully seated (`adapter_end_y = 112.4 mm`), the catch sits `0.25 mm` behind it (`latch_catch_y = 112.65 mm`) in its completely relaxed (`0 mm` deflection) state. The beam only deflects briefly during insertion and removal.
2. **Low-strain cantilever geometry:**
   - Free length from floor root to catch: $L \approx 40.6\text{ mm}$ (`beam_root_y = 72.0 mm` to `latch_catch_y = 112.65 mm`)
   - Beam width: $b = 16.0\text{ mm}$
   - Beam thickness: $t = 2.4\text{ mm}$ (`Z = 2.6 .. 5.0 mm`), leaving a **`2.6 mm` underside deflection pocket** (`Z = 0 .. 2.6 mm`) bridged by the `~24 mm` solid outer rails so the beam never pinches against the wearer/backing.
   - Required deflection to clear the `2.4 mm` catch: $\delta \approx 2.5\text{ mm}$.
   - Peak bending strain at the cantilever root:
     $$\varepsilon_{\max} = \frac{3 t \delta}{2 L^2} = \frac{3 \times 2.4 \times 2.5}{2 \times 40.6^2} \approx \mathbf{0.55\%}$$
     (well under half of PLA's elastic limit, and ~1/6th of PETG's).
   - Nominal thumb release force in PLA ($E \approx 3200\text{ MPa}$):
     $$F = \frac{E b t^3 \delta}{4 L^3} \approx \mathbf{6.6\text{ N}} \text{ (~0.67 kg / 1.5 lb)}$$
     Crisp enough to prevent accidental unlatching while easy to press with one thumb.
3. **Optimal FDM filament orientation:** Because the harness prints flat on `Z = 0`, extrusion paths run **continuously lengthwise** along the Y-axis cantilever beam rather than across Z layer lines, maximizing bending fatigue life.

### Slicing & Tuning
- `scripts/printing.py` applies clean build-plate-only breakaway support (`normal(auto)`, `0.20 mm` top Z-distance, `0.35 mm` XY distance) strictly beneath the `2.6 mm` floor recess on `harness_plate` and `fit_test_track`.
- Stiffness can be tuned without editing geometry code by setting `latch_beam_thickness` in `fits.json` (e.g., `2.1` mm for a softer click, `2.6` mm for a firmer click — remember to keep `floor_z - beam_thickness >= catch_height`).

---

## 3. Documented Alternative Latch Concepts (Kept for Future Reference)

Both alternatives below were prototyped in SolidCraft via [`scripts/render_concepts.py`](../scripts/render_concepts.py) and remain preserved as ready-to-revive options if future requirements change (e.g., wanting zero supports on the harness, swappable PETG springs, or a 100% solid `Z = 0` underside).

### Concept 1: Snap-In Replaceable Push-Down Thumb Latch

![Concept 1 multi-view](../snapshots/concepts/concept_1_snap_in_latch.png)

- **Architecture:** Identical external silhouette, ergonomics, and beam mechanics to Concept 2, split into two support-free parts:
  1. **Harness plate** with a dropped T-anchor socket (`Y = 66..76 mm`, `22 mm` wide, `1.5 mm` solid floor shelf underneath) and open `16.8 mm` cantilever channel. Prints **100% support-free**.
  2. **Separate 2 g snap-in latch tongue** printed **flat on its side** (zero supports, ultra-crisp 28° ramp, 4° undercut tooth, and transverse thumb-pad ribs, with continuous lengthwise perimeters).
- **Retention:** Drops straight down into the T-anchor pocket from the track side. Whenever any adapter or clincher is installed, the adapter base sits directly on top of the T-anchor root, making it physically impossible for the latch to lift out. (A tiny side interference nub can retain it when the harness is empty.)
- **When to revisit Concept 1:**
  - If heavy daily cycling ever causes PLA fatigue or creep on the integral Concept 2 beam — Concept 1 lets you swap just a 2 g PETG/Nylon spring in 10 minutes without reprinting the harness.
  - If you want an accent-colored thumb pad without AMS filament swaps.
  - If you want to ship 3 latch stiffnesses (soft `2.0 mm` / medium `2.4 mm` / firm `2.8 mm`) on a single support-free plate.

### Concept 3: Dual Side-Squeeze Seesaw Rail Latch

![Concept 3 multi-view](../snapshots/concepts/concept_3_side_squeeze_latch.png)

- **Architecture:** Monolithic, **100% support-free** harness plate with a **completely solid `Z = 0` track floor** (no underside deflection pocket at all).
- **Kinematics:** Each rear corner (`Y = 112.6 .. 128.0 mm`) forms a horizontal seesaw rocker connected to the main rail by a `2.6 mm` flexure pivot bridge at `Y = 117.6 .. 120.2 mm`:
  - **Insertion:** Sliding an adapter in engages twin `35°` entry ramps on the inward-facing teeth (`Y = 112.65 mm`), pivoting both teeth outward until they snap shut behind the adapter.
  - **Release:** Squeezing the two contoured rear side wings (`Y = 120.8 .. 126.8 mm`, protruding `+3.2 mm` per side) **inward** closes the `2.6 mm` rear gap and swings the front teeth **outward** clear of the adapter.
- **Trade-offs (why Concept 2 was chosen instead):**
  - Pinching two opposite side wings is harder one-handed with wet/slippery hands than pressing one broad center thumb pad straight down.
  - The short flexure pivot experiences higher localized bending strain than a `40 mm` longitudinal cantilever, making PETG strongly preferable over PLA.
  - Adds `+3.2 mm` external side wings at the rear corners, slightly widening the silhouette.
- **When to revisit Concept 3:**
  - If an application requires an unbroken, sealed `Z = 0` backing face with zero underside cavity, and prints in PETG or Nylon.

---

## 4. Re-generating the Concept Prototypes

The standalone prototype generator for all three latch concepts lives in [`scripts/render_concepts.py`](../scripts/render_concepts.py):

```bash
python3 scripts/render_concepts.py
```

It rebuilds the three SolidCraft prototypes in `scripts/build/concepts/` (gitignored) and refreshes the 2×2 comparison sheets in [`snapshots/concepts/`](../snapshots/concepts/).
