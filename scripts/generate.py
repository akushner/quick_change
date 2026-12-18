#!/usr/bin/env python3
"""Generate SolidCraft command scripts for all Quick-Change parts, fit tests, and assemblies.

Usage:
  python3 scripts/generate.py
  python3 scripts/generate.py --list-profiles
  python3 scripts/generate.py --profile validation_mock --clincher-style organic_buttress --describe
  python3 scripts/generate.py --o-ring-boss-width 10 --stem-pitch-deg 0 --describe
"""
from __future__ import annotations

import argparse
import os
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "lib"))
sys.path.insert(0, str(HERE))

import assembly  # noqa: E402
import clincher  # noqa: E402
import config as cfg_mod  # noqa: E402
import fit_test  # noqa: E402
import harness  # noqa: E402
import printing  # noqa: E402
import solidcraft as sc  # noqa: E402
import vac_u_lock  # noqa: E402


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Generate SolidCraft build scripts for the Quick-Change harness, adapters, and clinchers."
    )
    p.add_argument("--profile", default="validation_mock", help="Toy profile name from toy_profiles.json.")
    p.add_argument("--profile-file", type=Path, help="Optional JSON file with toy profiles.")
    p.add_argument("--config-file", type=Path, help="Optional JSON file overriding build_config.json.")
    p.add_argument("--clincher-style", choices=cfg_mod.CLINCHER_STYLES, help="Override clincher style.")
    p.add_argument("--o-ring-boss-width", type=float, help="Override harness_o_ring_boss.boss_width (mm).")
    p.add_argument("--o-ring-boss-length", type=float, help="Override harness_o_ring_boss.boss_length (mm).")
    p.add_argument("--o-ring-boss-top-z-offset", type=float, help="Override harness_o_ring_boss.top_z_offset (mm).")
    p.add_argument("--o-ring-groove-depth", type=float, help="Override harness_o_ring_boss.groove_depth (mm).")
    p.add_argument("--stem-pitch-deg", "--pitch-deg", dest="stem_pitch_deg", type=float,
                   help="Override vac_u_lock_adapter.pitch_deg (degrees).")
    p.add_argument("--with-legacy-stem", action="store_true",
                   help="Also emit vac_u_lock_adapter_legacy using the preserved cq_params3 profile.")
    p.add_argument("--list-profiles", action="store_true", help="List available toy profiles and exit.")
    p.add_argument("--describe", action="store_true", help="Print resolved configuration JSON.")
    return p


def apply_cli_overrides(config: cfg_mod.BuildConfig, args: argparse.Namespace) -> cfg_mod.BuildConfig:
    o_ring = config.harness_o_ring_boss
    if args.o_ring_boss_width is not None:
        o_ring = replace(o_ring, boss_width=args.o_ring_boss_width)
    if args.o_ring_boss_length is not None:
        o_ring = replace(o_ring, boss_length=args.o_ring_boss_length)
    if args.o_ring_boss_top_z_offset is not None:
        o_ring = replace(o_ring, top_z_offset=args.o_ring_boss_top_z_offset)
    if args.o_ring_groove_depth is not None:
        o_ring = replace(o_ring, groove_depth=args.o_ring_groove_depth)

    vac = config.vac_u_lock_adapter
    if args.stem_pitch_deg is not None:
        vac = replace(vac, pitch_deg=args.stem_pitch_deg)

    updated = replace(config, harness_o_ring_boss=o_ring, vac_u_lock_adapter=vac)
    updated.validate()
    return updated


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    profiles = cfg_mod.load_profiles(args.profile_file)
    if args.list_profiles:
        for name in sorted(profiles):
            print(f"{name}: {profiles[name].description or 'No description.'}")
        return 0

    if args.profile not in profiles:
        parser.error(f"Unknown profile '{args.profile}'. Use --list-profiles to see valid names.")

    base_config = cfg_mod.load_build_config(args.config_file)
    profile = profiles[args.profile]
    config = cfg_mod.resolve_build_config(base_config, profile)
    if sc.FITS:
        config = cfg_mod.apply_fits_overrides(config, sc.FITS)
        print(
            "fits from %s: %s"
            % (sc.FITS_FILE, ", ".join(f"{k} {v:g}" for k, v in sorted(sc.FITS.items())))
        )
    config = apply_cli_overrides(config, args)
    clincher_style = args.clincher_style or config.clincher.style

    if args.describe:
        print(cfg_mod.describe_configuration(profile, config, clincher_style))

    # Clear sc.FITS before registering params because apply_fits_overrides already applied them
    saved_fits = dict(sc.FITS)
    sc.FITS.clear()
    sc.reset()
    build_dir = str(HERE / "build")
    sc.start(build_dir, cfg_mod.COLOURS)
    params = cfg_mod.register_solidcraft_params(sc, config, profile)
    sc.FITS.update(saved_fits)

    # Build parts
    harness.build_harness_plate(sc, config, params)
    if config.harness.pin_boss_enabled:
        harness.build_retaining_pin(sc, config)
    vac_u_lock.build_vac_u_lock_adapter(sc, config)
    if args.with_legacy_stem:
        vac_u_lock.build_vac_u_lock_adapter(
            sc,
            config,
            legacy_stem=True,
            part_name="vac_u_lock_adapter_legacy",
            title="Vac-U-Lock adapter (legacy stem)",
        )
    clincher.build_mock_toy(sc, profile, config)
    clincher.build_clinchers(sc, profile, config, clincher_style)
    fit_test.build_fit_test(sc, config, params)

    # Write parts.txt manifest (consumed by build.sh, report.py, overhangs.py)
    with open(os.path.join(build_dir, "parts.txt"), "w", encoding="utf-8") as f:
        for nm, title, note, hw in sc.PARTS:
            f.write(f"{nm}\t{title}\t{'hardware' if hw else 'print'}\t{note}\n")

    assembly.write(sc, config, profile.name, clincher_style)
    printing.write(sc, name="quick-change")

    printed_count = sum(1 for *_, hw in sc.PARTS if not hw)
    hw_count = sum(1 for *_, hw in sc.PARTS if hw)
    print(
        f"generated {len(sc.PARTS)} parts ({printed_count} printed, {hw_count} reference/hardware), "
        f"2 assemblies, and plates.json for profile '{profile.name}' ({clincher_style})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
