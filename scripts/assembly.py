"""SolidCraft assemblies with sliding dovetail joints and Play-mode motion studies.

Writes:
  - build/assembly.json            -> solidcraft/assembly.solidcraft (harness + split clincher + mock toy)
  - build/assembly_vac_u_lock.json -> solidcraft/assembly_vac_u_lock.solidcraft (harness + Vac-U-Lock adapter)
  - build/model.json               -> ownership & latch metadata used by verify.py
"""
from __future__ import annotations

import json
import os

from config import BuildConfig


def _write_json(path: str, commands: list[dict]):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"commands": commands}, f, indent=1)


def _assembly_clincher(sc, config: BuildConfig):
    """Harness + sliding bottom cradle + sliding top lock + seated mock toy (+ optional legacy pin)."""
    cmds = []
    floor_z = config.harness.floor_z
    slide_out = 95.0

    def add(command, **params):
        cmds.append({"command": command, "params": params})

    parts = ["harness_plate", "clincher_bottom_cradle", "clincher_top_lock", "mock_toy"]
    if config.harness.pin_boss_enabled:
        parts.insert(1, "retaining_pin")

    for name in parts:
        add(
            "component.insert_design",
            path=f"../../solidcraft/{name}.solidcraft",
            name=name,
            parent="root",
        )

    for occ in ("clincher_bottom_cradle", "clincher_top_lock", "mock_toy"):
        add("occurrence.move", occurrence=occ, translate=[0.0, 0.0, floor_z])

    add("occurrence.ground", occurrence="harness_plate", grounded=True)
    if config.harness.pin_boss_enabled:
        add("joint.as_built", type="rigid", a="harness_plate", b="retaining_pin", name="Pin in harness")

    add(
        "joint.as_built",
        type="slider",
        a="harness_plate",
        b="clincher_bottom_cradle",
        at={"occurrence": "harness_plate", "point": [0.0, config.adapter_start_y, floor_z], "z": [0.0, 1.0, 0.0]},
        limits=[[0.0, slide_out]],
        name="Bottom slide",
    )
    add(
        "joint.as_built",
        type="slider",
        a="harness_plate",
        b="clincher_top_lock",
        at={"occurrence": "harness_plate", "point": [0.0, config.split_y, floor_z], "z": [0.0, 1.0, 0.0]},
        limits=[[0.0, slide_out]],
        name="Top slide",
    )
    add("joint.as_built", type="rigid", a="clincher_bottom_cradle", b="mock_toy", name="Toy in cradle")
    add(
        "motion.study",
        name="Slide",
        steps=40,
        keys=[{"joint": "Top slide", "points": [[0, 0.0], [20, 60.0], [40, 0.0]]}],
    )
    add("view.isometric")
    add("view.fit")
    _write_json(os.path.join(sc.BUILD, "assembly.json"), cmds)


def _assembly_vac_u_lock(sc, config: BuildConfig):
    """Harness + sliding Vac-U-Lock stem adapter (+ optional legacy pin)."""
    cmds = []
    floor_z = config.harness.floor_z
    slide_out = 95.0

    def add(command, **params):
        cmds.append({"command": command, "params": params})

    parts = ["harness_plate", "vac_u_lock_adapter"]
    if config.harness.pin_boss_enabled:
        parts.insert(1, "retaining_pin")

    for name in parts:
        add(
            "component.insert_design",
            path=f"../../solidcraft/{name}.solidcraft",
            name=name,
            parent="root",
        )

    add("occurrence.move", occurrence="vac_u_lock_adapter", translate=[0.0, 0.0, floor_z])
    add("occurrence.ground", occurrence="harness_plate", grounded=True)
    if config.harness.pin_boss_enabled:
        add("joint.as_built", type="rigid", a="harness_plate", b="retaining_pin", name="Pin in harness")

    add(
        "joint.as_built",
        type="slider",
        a="harness_plate",
        b="vac_u_lock_adapter",
        at={"occurrence": "harness_plate", "point": [0.0, config.adapter_start_y, floor_z], "z": [0.0, 1.0, 0.0]},
        limits=[[0.0, slide_out]],
        name="Adapter slide",
    )
    add(
        "motion.study",
        name="Slide",
        steps=40,
        keys=[{"joint": "Adapter slide", "points": [[0, 0.0], [20, 65.0], [40, 0.0]]}],
    )
    add("view.isometric")
    add("view.fit")
    _write_json(os.path.join(sc.BUILD, "assembly_vac_u_lock.json"), cmds)


def write(sc, config: BuildConfig, profile_name: str, clincher_style: str):
    _assembly_clincher(sc, config)
    _assembly_vac_u_lock(sc, config)

    lt = config.harness_latch
    meta = {
        "profile": profile_name,
        "clincher_style": clincher_style,
        "floor_z": config.harness.floor_z,
        "side_clearance": config.adapter.side_clearance,
        "clincher_z_clearance": config.adapter.z_clearance,
        "vac_side_clearance": config.vac_u_lock_adapter.side_clearance,
        "vac_z_clearance": config.vac_u_lock_adapter.z_clearance,
        "latch_enabled": lt.enabled,
        "latch_catch_box": {
            "x_abs_max": (lt.beam_width / 2.0) + 0.5,
            "y_min": config.latch_catch_y - 0.5,
            "y_max": config.latch_catch_y + lt.catch_flat_length + lt.ramp_length + 10.0,
            "z_min": config.harness.floor_z - 0.2,
            "z_max": config.harness.floor_z + lt.catch_height + 0.3,
            "max_vol_mm3": lt.beam_width * (lt.catch_flat_length + lt.ramp_length + 10.0) * lt.catch_height,
        },
        "owner": sc.OWNER,
    }
    with open(os.path.join(sc.BUILD, "model.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
