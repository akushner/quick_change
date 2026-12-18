# Quick-Change Clincher & Adapter System

Parametric SolidCraft CAD generator, automated interference/printability verification, fit-test coupons, and Bambu Studio print projects for the Quick-Change harness plate (with integrated push-down thumb latch), split toy clinchers, and Vac-U-Lock stem adapter.

| Clincher assembly | Vac-U-Lock assembly | Section cutaway |
|---|---|---|
| ![Clincher assembly](snapshots/clincher_assembly.png) | ![Vac-U-Lock assembly](snapshots/vac_u_lock_assembly.png) | ![Clincher cutaway](snapshots/clincher_section.png) |

| Harness plate (Concept 2 latch) | Fit-test coupon (live latch) | Sliding clincher |
|---|---|---|
| ![Harness plate](snapshots/harness_plate.png) | ![Fit-test coupon](snapshots/fit_test_track.png) | ![Sliding clincher](snapshots/slide_clincher.gif) |

Open [`solidcraft/assembly.solidcraft`](solidcraft/assembly.solidcraft) or [`solidcraft/assembly_vac_u_lock.solidcraft`](solidcraft/assembly_vac_u_lock.solidcraft) in SolidCraft and press **Play** on the **Slide** motion study (or drag the dovetail slider directly) to inspect travel and clearances.

## Printing

You don't need to run any code to print the default `validation_mock` (`organic_buttress`) set. Ready-to-slice Bambu Studio plates live in [`print/`](print/):

1. Open [`print/quick-change-A1.3mf`](print/quick-change-A1.3mf) in Bambu Studio (2.9 or later) — **4 plates, 6h43 total, 218 g PLA, zero slicer warnings**.
2. **Print Plate 1 (`Fit test`) first** (~1h26, 54 g): includes `fit_test_track` (tapered 45° dovetail track, live full-scale Concept 2 push-down thumb latch, angled 2.5 mm webbing slot, and 4 mm O-ring anchor boss) plus three notched dovetail slider keys that click behind the latch:
   - **1 notch**: `0.15 mm` side clearance
   - **2 notches**: `0.20 mm` nominal side clearance
   - **3 notches**: `0.25 mm` side clearance
3. If a tighter/looser key or softer/firmer latch feels best on your printer/filament, drop overrides into [`fits.json`](fits.json) (for example `{"side_clearance": 0.25, "latch_beam_thickness": 2.2}`) and rebuild.
4. Bed-oriented, watertight binary STLs (`0` open edges across all 8 printed parts) live in [`stl/`](stl/), and STEP solids/assemblies live in [`step/`](step/).

## Documentation

- **[docs/DESIGN.md](docs/DESIGN.md)** — dovetail clearance budget, Concept 2 compliant thumb-latch mechanics & PLA strain math, DFM fixes, and documented alternative latch concepts (**Concept 1: Snap-In Replaceable** and **Concept 3: Dual Side-Squeeze Seesaw**) with multi-view renderings.

## Repository Layout

| Path | Contents |
|---|---|
| `build_config.json` | Shared harness, integral thumb latch, O-ring boss, adapter, clincher, and Vac-U-Lock dimensions |
| `toy_profiles.json` | Named lathe-style toy/device profiles |
| `fits.json` | Optional local tolerance overrides (`side_clearance`, `clincher_z_clearance`, `latch_beam_thickness`, etc.) |
| `docs/DESIGN.md` | Mechanical design rationale, latch beam math, and alternative latch concepts (#1 & #3) |
| `lib/` | Shared SolidCraft command builder (`solidcraft.py`) and 2D arc/loop helpers (`geo.py`) |
| `scripts/` | Modular part generators (`harness.py`, `vac_u_lock.py`, `clincher.py`, `fit_test.py`, `assembly.py`, `printing.py`), CLI (`generate.py`), verification (`verify.py`, `report.py`, `overhangs.py`), plate packer (`plates.py`), concept prototype renderer (`render_concepts.py`), and runners (`build.sh`, `make_plates.sh`, `render.sh`) |
| `solidcraft/`, `step/`, `stl/` | Generated parametric SolidCraft designs, STEP solids/assemblies, and bed-oriented STLs |
| `print/` | Slice-verified Bambu Studio `.3mf` project, plate SVG diagram, and time/plastic summary |
| `snapshots/` | SolidCraft-rendered PNG views, sliding-joint GIF, and `concepts/` 4-view comparison sheets |
| `legacy/` | Archived original CadQuery scripts (`quick_change.py`, `validate_vac_u_lock_adapter.py`) kept for reference |

## Rebuilding & Verification

Requires `solidcraft-cli` and standard-library Python 3 (plus Bambu Studio only to regenerate `.3mf` plates):

```bash
# Full rebuild: all parts, both assemblies, interference sweep, watertightness report & overhang audit
./scripts/build.sh

# Rebuild a single part + assemblies + checks
./scripts/build.sh harness_plate

# Override clincher style, profile, or one-off tuning parameters
./scripts/build.sh --profile validation_mock --clincher-style legacy_rectangular
./scripts/build.sh --o-ring-boss-width 10 --stem-pitch-deg 0 --describe

# Apply custom clearance or latch-stiffness overrides without editing build_config.json
FITS=fits.json ./scripts/build.sh

# Re-pack and slice-verify Bambu Studio .3mf plates (supports --printer, --mixed)
./scripts/make_plates.sh

# Re-render PNG snapshots and sliding animation GIF
./scripts/render.sh

# Re-render the 4-view comparison sheets for Latch Concepts 1, 2, and 3
python3 scripts/render_concepts.py
```

List available toy profiles:

```bash
python3 scripts/generate.py --list-profiles
```

## Profile Schema (`toy_profiles.json`)

```json
{
  "profiles": {
    "my_device": {
      "description": "Short note for humans.",
      "base_diameter": 76.2,
      "straight_height": 8.89,
      "bell_mid_radius": 36.0,
      "bell_mid_height": 13.97,
      "neck_diameter": 44.45,
      "neck_height": 19.05,
      "shaft_mid_radius": 23.8,
      "shaft_mid_height": 24.05,
      "shaft_diameter": 48.26,
      "shaft_height": 29.05,
      "total_height": 60.0,
      "opening_diameter": 44.45,
      "build_overrides": {
        "clincher": {
          "top_half_width": 32.0,
          "shoulder_half_width": 44.0
        }
      }
    }
  }
}
```
