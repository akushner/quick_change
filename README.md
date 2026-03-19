# Quick-Change Clincher Generator

This directory is the source of truth for the CadQuery generator. It has its own git repo so the CAD model can evolve independently from the rest of the scratch files in the workspace.

## Quick Start

List profiles:

```bash
python quick_change.py --list-profiles
```

Generate the default organic-buttress clincher as STEP files:

```bash
python quick_change.py
```

Generate STEP, STL, and a preview:

```bash
python quick_change.py --formats step stl --preview-svg
```

Outputs land in `cad_out/<style>/`.

## Compare Styles

The legacy rectangular clincher is preserved in `old_build_full_clincher()` and can still be built directly:

```bash
python quick_change.py --clincher-style legacy_rectangular --preview-svg
```

To export both styles side by side for comparison:

```bash
python quick_change.py --compare-styles --parts clincher_bottom_cradle clincher_top_lock
```

That writes:

- `cad_out/compare/organic_buttress/...`
- `cad_out/compare/legacy_rectangular/...`
- `cad_out/compare/<profile>_clincher_style_comparison.svg`

## Files

- `build_config.json`: shared machine dimensions and clincher-style tuning.
- `toy_profiles.json`: named lathe-style toy/device profiles.
- `quick_change.py`: CLI and geometry builders.

The organic buttress uses the lofted section stack itself for the softer outer form. The legacy rectangular style keeps the original explicit top-edge fillet. By default, the clincher center and split are derived from an area-balanced point across the tapered adapter span, and `contact_ring_height` controls how much material remains above the neck.

## Profile Schema

Profiles are keyed by name in `toy_profiles.json`:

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

## Preview

`--preview-svg` writes a lightweight isometric SVG that opens cleanly in macOS Preview:

```bash
python quick_change.py --preview-svg
open cad_out/organic_buttress/validation_mock_preview.svg
```
