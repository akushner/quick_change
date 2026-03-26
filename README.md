# Quick-Change Clincher Generator

This directory is the source of truth for the CadQuery generator. It has its own git repo so the CAD model can evolve independently from the rest of the scratch files in the workspace.

## Quick Start

List profiles:

```bash
python quick_change.py --list-profiles
```

Generate the full default set as STEP files, including the stem adapter
(Vac-U-Lock adapter):

```bash
python quick_change.py
```

Generate STEP, STL, 3MF, and a preview:

```bash
python quick_change.py --formats step stl 3mf --preview-svg
```

Outputs land in `cad_out/<style>/`.

For one-off O-ring boss tuning without editing JSON:

```bash
python quick_change.py \
  --parts harness_plate \
  --o-ring-boss-width 14 \
  --o-ring-boss-length 20 \
  --o-ring-boss-top-z-offset -2 \
  --o-ring-groove-depth 7.5 \
  --describe
```

Persistent defaults still live in `build_config.json`.

For one-off stem pitch tuning:

```bash
python quick_change.py --parts vac_u_lock_adapter --stem-pitch-deg 0 --describe
```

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

- `build_config.json`: shared machine dimensions, harness O-ring boss tuning, harness groove label text, stem/Vac-U-Lock adapter tuning, and clincher-style tuning.
- `toy_profiles.json`: named lathe-style toy/device profiles.
- `quick_change.py`: CLI and geometry builders.
- `validate_vac_u_lock_adapter.py`: repeatable check that the preserved legacy stem adapter still matches `cq_params3.py`.

The organic buttress uses the lofted section stack itself for the softer outer form. The legacy rectangular style keeps the original explicit top-edge fillet. By default, the clincher center and split are derived from an area-balanced point across the tapered adapter span, and `contact_ring_height` controls how much material remains above the neck. The harness plate now also supports mirrored O-ring anchor bosses through the `harness_o_ring_boss` config block, with default placement centered between the two webbing slots. The stem adapter is exported as `*_vac_u_lock_adapter.*`; its adapter base, dome placement, pitch, and weld datum still follow `cq_params3.py`, while the stem silhouette itself is now parameterized in `build_config.json`. The original stem silhouette is preserved in `old_build_vac_u_lock_adapter()` and `old_build_vac_u_lock_stem_shaft()` for comparison.
The split clincher exports now include the resolved opening diameter in the filename, for example `validation_mock_clincher_bottom_25mm.step` and `validation_mock_clincher_top_25mm.step`. Each clincher half is exported as a multi-body part: the base clincher body plus a matching size insert body recessed into the flat top face of the clincher base plate. That keeps matching pairs obvious after printing and makes two-color assignment straightforward in Bambu Studio or after importing into Onshape while limiting the color change to a shallow set of top layers.
The harness plate now follows the same shallow inlay pattern inside the dovetail groove. The two-line message lives in the `harness_label` config block, is centered high on the plate where the groove is wider, and exports as a base body plus a matching text insert body so the lettering can be assigned a contrasting color without changing the outer harness silhouette.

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

`opening_diameter` is optional. If omitted, the clincher filename and engraved pairing mark fall back to `neck_diameter`.

## Preview

`--preview-svg` writes a lightweight isometric SVG that opens cleanly in macOS Preview:

```bash
python quick_change.py --preview-svg
open cad_out/organic_buttress/validation_mock_preview.svg
```

## Vac-U-Lock Adapter

The stem adapter is exported as `validation_mock_vac_u_lock_adapter.*` by default. Its current tuning dimensions live in the `vac_u_lock_adapter` section of `build_config.json`.

You can validate the preserved legacy adapter against the original `cq_params3.py` reference with:

```bash
python validate_vac_u_lock_adapter.py
```

If your reference file lives elsewhere:

```bash
python validate_vac_u_lock_adapter.py --reference-file /path/to/cq_params3.py
```
