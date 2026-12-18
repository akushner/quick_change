#!/usr/bin/env python3
"""Verify both Quick-Change assemblies across their dovetail slide travel using SolidCraft.

Checks:
  1. Seated pose (0 mm): ZERO interference across all bodies in both assemblies.
     Reports exact clearances (dovetail track, latch catch gap, toy seat).
  2. Slide-out sweep: drives adapters out along +Y (clincher top +15/+45 mm, bottom +75 mm;
     Vac-U-Lock +15/+30/+60 mm). With the Concept 2 integral thumb latch enabled, rigid-body
     sweeps only allow overlap strictly inside the deflectable spring-latch catch & thumb-pad
     envelope (which is pressed down 2.5 mm during removal); ANY overlap on rails, track walls,
     or clincher flanks fails immediately.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "build")
CLI = os.environ.get("SOLIDCRAFT_CLI", "solidcraft-cli")
NEAR = float(os.environ.get("NEAR", "1.5"))


def _load_meta():
    with open(os.path.join(OUT, "model.json"), encoding="utf-8") as f:
        return json.load(f)


def _run_cmds(asm_path: str, cmds: list[dict], tag: str):
    script = os.path.join(OUT, f"verify_{tag}.json")
    result = os.path.join(OUT, f"verify_{tag}_result.json")
    with open(script, "w", encoding="utf-8") as f:
        json.dump({"commands": cmds}, f)
    subprocess.run(
        [CLI, "run", script, "--in", asm_path, "--results", "--json-out", result, "--quiet"],
        check=True,
    )
    with open(result, encoding="utf-8") as f:
        return json.load(f)


def _is_deflecting_latch_overlap(meta: dict, it: dict) -> bool:
    """True if interference during a rigid slide-out sweep lies strictly inside the spring latch tooth/pad."""
    if not meta.get("latch_enabled"):
        return False
    box = meta["latch_catch_box"]
    cx, cy, cz = it["center"]
    return (
        abs(cx) <= box["x_abs_max"]
        and box["y_min"] <= cy <= box["y_max"]
        and box["z_min"] <= cz <= box["z_max"]
        and it["volume_mm3"] <= box["max_vol_mm3"]
    )


def verify_vac_u_lock(meta: dict) -> tuple[list[str], list[str]]:
    asm = os.path.join(REPO, "solidcraft", "assembly_vac_u_lock.solidcraft")
    slides = [0.0, 15.0, 30.0, 60.0]
    cmds = []
    for y in slides:
        cmds.append({"command": "joint.drive", "params": {"joint": "Adapter slide", "value": y, "quiet": True}})
        cmds.append({
            "command": "inspect.interference",
            "params": {"bodies": ["Harness plate", "Vac-U-Lock adapter"], "budget_s": 60},
        })
        cmds.append({
            "command": "inspect.clearance",
            "params": {"bodies": ["Harness plate", "Vac-U-Lock adapter"], "clearance": NEAR},
        })

    res = _run_cmds(asm, cmds, "vac")
    lines = ["=== Vac-U-Lock assembly (assembly_vac_u_lock.solidcraft) ==="]
    errors = []
    for i, y in enumerate(slides):
        block = res[i * 3 : (i + 1) * 3]
        clashes = block[1].get("interferences", [])
        clr = block[2]
        real_clashes = []
        latch_notes = []
        for it in clashes:
            if y > 0.0 and _is_deflecting_latch_overlap(meta, it):
                latch_notes.append(f"spring latch engaged ({it['volume_mm3']:.1f} mm3 at {[round(c, 1) for c in it['center']]})")
            else:
                real_clashes.append(it)
        suffix = f"  [{'; '.join(latch_notes)}]" if latch_notes else ""
        lines.append(f"  slide +{y:4.1f} mm: {len(real_clashes)} unintended interference(s){suffix}")
        for it in real_clashes:
            msg = f"CLASH at +{y:.1f} mm: {it['a']} vs {it['b']} ({it['volume_mm3']:.3f} mm3 at {[round(c, 1) for c in it['center']]})"
            lines.append("    " + msg)
            errors.append(msg)
        if y == 0.0:
            for it in sorted(clr.get("near", []), key=lambda x: x["distance_mm"]):
                lines.append(
                    f"    clearance {it['a']} <-> {it['b']}: {it['distance_mm']:.3f} mm "
                    f"at {[round(v, 1) for v in it['from']]}"
                )
    return lines, errors


def verify_clincher(meta: dict) -> tuple[list[str], list[str]]:
    asm = os.path.join(REPO, "solidcraft", "assembly.solidcraft")
    poses = [
        ("seated (0, 0)", 0.0, 0.0),
        ("top out +15 mm", 0.0, 15.0),
        ("top out +45 mm", 0.0, 45.0),
        ("bottom out +75 mm (top clear)", 75.0, 95.0),
    ]
    cmds = []
    for _, bot_y, top_y in poses:
        cmds.append({"command": "joint.drive", "params": {"joint": "Bottom slide", "value": bot_y, "quiet": True}})
        cmds.append({"command": "joint.drive", "params": {"joint": "Top slide", "value": top_y, "quiet": True}})
        if bot_y == 0.0 and top_y == 0.0:
            cmds.append({"command": "inspect.interference", "params": {"budget_s": 60}})
            cmds.append({"command": "inspect.clearance", "params": {"clearance": NEAR}})
        else:
            bodies = ["Harness plate", "Clincher bottom cradle", "Clincher top lock"]
            cmds.append({"command": "inspect.interference", "params": {"bodies": bodies, "budget_s": 60}})
            cmds.append({"command": "inspect.clearance", "params": {"bodies": bodies, "clearance": NEAR}})

    res = _run_cmds(asm, cmds, "clincher")
    lines = ["=== Clincher assembly (assembly.solidcraft) ==="]
    errors = []
    for i, (label, bot_y, top_y) in enumerate(poses):
        block = res[i * 4 : (i + 1) * 4]
        clashes = block[2].get("interferences", [])
        clr = block[3]
        real_clashes = []
        latch_notes = []
        is_sliding = (bot_y > 0.0 or top_y > 0.0)
        for it in clashes:
            if is_sliding and _is_deflecting_latch_overlap(meta, it):
                latch_notes.append(f"spring latch engaged ({it['volume_mm3']:.1f} mm3 at {[round(c, 1) for c in it['center']]})")
            else:
                real_clashes.append(it)
        suffix = f"  [{'; '.join(latch_notes)}]" if latch_notes else ""
        lines.append(f"  pose {label}: {len(real_clashes)} unintended interference(s){suffix}")
        for it in real_clashes:
            msg = f"CLASH at {label}: {it['a']} vs {it['b']} ({it['volume_mm3']:.3f} mm3 at {[round(c, 1) for c in it['center']]})"
            lines.append("    " + msg)
            errors.append(msg)
        if not is_sliding:
            for it in sorted(clr.get("near", []), key=lambda x: x["distance_mm"]):
                lines.append(
                    f"    clearance {it['a']} <-> {it['b']}: {it['distance_mm']:.3f} mm "
                    f"at {[round(v, 1) for v in it['from']]}"
                )
    return lines, errors


def main() -> int:
    meta = _load_meta()
    all_lines, all_errors = [], []
    for fn in (verify_vac_u_lock, verify_clincher):
        lines, errors = fn(meta)
        all_lines.extend(lines)
        all_errors.extend(errors)

    print("\n".join(all_lines))
    if all_errors:
        print(f"\nFAILED: {len(all_errors)} unintended interference(s) detected.", file=sys.stderr)
        return 1
    print("\nPASS: zero unintended interference across both assemblies and full slide-out sweeps.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
