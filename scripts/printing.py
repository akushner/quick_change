"""Bambu Studio slicer manifest (written to scripts/build/plates.json)."""
from __future__ import annotations

import json
import os

from config import COLOURS

FILAMENTS = [
    ("Slate", COLOURS["slate"], "PLA"),
    ("Teal", COLOURS["teal"], "PLA"),
    ("Amber", COLOURS["amber"], "PLA"),
    ("Sand", COLOURS["sand"], "PLA"),
]

FILAMENT = {
    "slate": "Slate",
    "teal": "Teal",
    "amber": "Amber",
    "sand": "Sand",
}

SLICE_ALL = {
    "wall_loops": "4",
    "sparse_infill_density": "30%",
    "brim_type": "no_brim",
}

SOLID = {"sparse_infill_density": "100%"}

# Clean build-plate-only breakaway support for the 2.6 mm floor recess under the Concept 2 cantilever latch
LATCH_SUPPORT = {
    "enable_support": "1",
    "support_type": "normal(auto)",
    "support_on_build_plate_only": "1",
    "support_threshold_angle": "30",
    "support_object_xy_distance": "0.35",
    "support_top_z_distance": "0.20",
    "support_interface_top_layers": "2",
}

# Organic clincher and pitched Vac-U-Lock stem have curved overhangs above the base
TREE_SUPPORT = {
    "enable_support": "1",
    "support_type": "tree(auto)",
    "support_on_build_plate_only": "1",
    "support_threshold_angle": "30",
    "support_object_xy_distance": "0.25",
    "support_top_z_distance": "0.16",
    "support_interface_top_layers": "2",
    "overhang_1_4_speed": "60",
    "overhang_2_4_speed": "30",
    "overhang_3_4_speed": "10",
}

SLICE = {
    "harness_plate": dict(wall_loops="5", sparse_infill_density="40%", **LATCH_SUPPORT),
    "clincher_bottom_cradle": dict(wall_loops="4", sparse_infill_density="30%", **TREE_SUPPORT),
    "clincher_top_lock": dict(wall_loops="4", sparse_infill_density="30%", **TREE_SUPPORT),
    "vac_u_lock_adapter": dict(wall_loops="5", sparse_infill_density="50%", **TREE_SUPPORT),
    "fit_test_track": dict(wall_loops="4", sparse_infill_density="30%", **LATCH_SUPPORT),
    "fit_test_key_tight": dict(SOLID),
    "fit_test_key_nom": dict(SOLID),
    "fit_test_key_loose": dict(SOLID),
}

FIT_PLATE = "Fit test"
FIT_PARTS = ("fit_test_track", "fit_test_key_tight", "fit_test_key_nom", "fit_test_key_loose")


def manifest(sc, name: str):
    printed = [(nm, title, note) for nm, title, note, hw in sc.PARTS if not hw]
    return {
        "name": name,
        "defaults": SLICE_ALL,
        "mixed_plates": [FIT_PLATE],
        "filaments": [{"name": n, "colour": c, "type": t} for n, c, t in FILAMENTS],
        "parts": [
            {
                "name": nm,
                "title": title,
                "stl": f"../../stl/{nm}.stl",
                "filament": FILAMENT[sc.LOOK[nm]],
                "settings": SLICE.get(nm, {}),
                "plate": FIT_PLATE if nm in FIT_PARTS else None,
            }
            for nm, title, note in printed
        ],
    }


def write(sc, name: str = "quick-change"):
    with open(os.path.join(sc.BUILD, "plates.json"), "w", encoding="utf-8") as f:
        json.dump(manifest(sc, name), f, indent=1)
