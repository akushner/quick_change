#!/usr/bin/env python3
"""Volume, body count, and watertightness of every printed part from SolidCraft and STL.

    python3 scripts/report.py [MODEL_DIR]

Exits non-zero if any printed part has != 1 solid body or any open/non-manifold STL edges.
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys

MODEL = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
BUILD = os.path.join(MODEL, "scripts", "build")
CLI = os.environ.get("SOLIDCRAFT_CLI", "solidcraft-cli")


def measure(name: str):
    path = os.path.join(MODEL, "solidcraft", name + ".solidcraft")
    out = subprocess.run([CLI, "eval", "--in", path], capture_output=True, text=True, check=True).stdout
    return json.loads(out).get("bodies", [])


def stl_size(name: str):
    """Return ((x, y, z) extent on bed, open_edge_count) for a binary STL."""
    with open(os.path.join(MODEL, "stl", name + ".stl"), "rb") as f:
        f.seek(80)
        n = struct.unpack("<I", f.read(4))[0]
        data = f.read(50 * n)
    lo, hi = [1e9] * 3, [-1e9] * 3
    edges: dict = {}
    for i in range(n):
        v = struct.unpack_from("<9f", data, 50 * i + 12)
        for k in range(9):
            lo[k % 3] = min(lo[k % 3], v[k])
            hi[k % 3] = max(hi[k % 3], v[k])
        p = [tuple(round(c, 4) for c in v[k : k + 3]) for k in (0, 3, 6)]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            e = (p[a], p[b]) if p[a] < p[b] else (p[b], p[a])
            edges[e] = edges.get(e, 0) + 1
    return [hi[i] - lo[i] for i in range(3)], sum(1 for c in edges.values() if c != 2)


def main() -> int:
    rows, bad = [], 0
    with open(os.path.join(BUILD, "parts.txt"), encoding="utf-8") as f:
        for line in f:
            name, title, kind, note = line.rstrip("\n").split("\t")
            if kind != "print":
                continue
            bodies = measure(name)
            vol = sum(b.get("volume_mm3", b.get("volume", 0.0)) for b in bodies)
            size, open_edges = stl_size(name)
            rows.append((name, title, len(bodies), vol / 1000.0, size, note, open_edges))
            bad += (len(bodies) != 1) or (open_edges > 0)

    print("%-24s %-26s %6s  %-24s %s" % ("part", "name", "cm3", "on the bed: x, y, z", "print"))
    for name, title, n, vol, size, note, open_edges in rows:
        flag = "" if n == 1 else f"   <-- {n} bodies"
        if open_edges:
            flag += f"   <-- {open_edges} open edges in STL"
        print(
            "%-24s %-26s %6.2f  %-24s %s%s"
            % (name, title, vol, "%.1f x %.1f x %.1f" % tuple(size), note, flag)
        )
    print("\n%d printed parts, %.1f cm3 of plastic if solid" % (len(rows), sum(r[3] for r in rows)))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
