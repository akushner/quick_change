"""Write SolidCraft designs from Python.

Adapted from printable-steam-engines/lib/solidcraft.py with support for
multi-body boolean combines, ellipse/loop lofts, revolves, spheres, and
flexible STL export names.
"""
from __future__ import annotations

import json
import math
import os
import sys

import geo

BUILD = None         # folder the command scripts go into
COLOURS = {}         # appearance name -> colour, e.g. "slate": "#3d4c5c"

PARAMS = {}          # name -> definition, in the order they must be added to a design
PARTS = []           # (name, title, print note, hardware?) in build order
LOOK = {}            # part -> the appearance it was given
OWNER = {}           # body name -> part it belongs to
COPIES = {}          # part -> the part it is a second one of


def reset():
    global BUILD
    BUILD = None
    COLOURS.clear()
    PARAMS.clear()
    PARTS.clear()
    LOOK.clear()
    OWNER.clear()
    COPIES.clear()


def start(build, colours):
    global BUILD
    BUILD = build
    COLOURS.update(colours)
    os.makedirs(build, exist_ok=True)


# -------------------------------------------------------------- parameters
def _num(x):
    return ("%.4f" % x).rstrip("0").rstrip(".") or "0"


class Sym:
    """A length that remembers how it follows from named parameters."""
    __slots__ = ("v", "e", "names", "prec")

    def __init__(self, v, e, names, prec=3):
        self.v, self.e, self.names, self.prec = float(v), e, frozenset(names), prec

    def at(self, need):
        return self.e if self.prec >= need else "(%s)" % self.e

    def __float__(self):
        return self.v

    def __int__(self):
        return int(round(self.v))

    def __repr__(self):
        return "Sym(%s = %s)" % (self.e, _num(self.v))

    def __add__(self, o):
        if isinstance(o, Sym):
            return Sym(self.v + o.v, "%s + %s" % (self.at(1), o.at(1)), self.names | o.names, 1)
        o = float(o)
        if o == 0:
            return self
        return Sym(self.v + o, "%s %s %s" % (self.at(1), "+" if o > 0 else "-", _num(abs(o))), self.names, 1)

    __radd__ = __add__

    def __sub__(self, o):
        if isinstance(o, Sym):
            return Sym(self.v - o.v, "%s - %s" % (self.at(1), o.at(2)), self.names | o.names, 1)
        return self + (-float(o))

    def __rsub__(self, o):
        o = float(o)
        if o == 0:
            return -self
        return Sym(o - self.v, "%s - %s" % (_num(o), self.at(2)), self.names, 1)

    def __neg__(self):
        return Sym(-self.v, "-%s" % self.at(3), self.names, 1)

    def __mul__(self, o):
        if isinstance(o, Sym):
            return self.v * o.v
        o = float(o)
        if o < 0:
            return -(self * (-o))
        return Sym(self.v * o, "%s * %s" % (self.at(2), _num(o)), self.names, 2)

    __rmul__ = __mul__

    def __truediv__(self, o):
        if isinstance(o, Sym):
            return self.v / o.v
        o = float(o)
        if o < 0:
            return -(self / (-o))
        return Sym(self.v / o, "%s / %s" % (self.at(2), _num(o)), self.names, 2)

    def __rtruediv__(self, o):
        return float(o) / self.v

    def __abs__(self):
        return self if self.v >= 0 else -self

    def __round__(self, n=None):
        return round(self.v, n)

    def __lt__(self, o):
        return self.v < float(o)

    def __le__(self, o):
        return self.v <= float(o)

    def __gt__(self, o):
        return self.v > float(o)

    def __ge__(self, o):
        return self.v >= float(o)

    def __eq__(self, o):
        return self.v == float(o)

    def __hash__(self):
        return hash(self.v)


def _load_fits():
    """Optional parameter overrides from $FITS or <repo>/fits.json."""
    path = os.environ.get("FITS")
    if not path:
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidate = os.path.join(repo_root, "fits.json")
        if not os.path.exists(candidate):
            return None, {}
        path = candidate
    with open(path, encoding="utf-8") as f:
        fits = json.load(f)
    for k, v in fits.items():
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            raise SystemExit("%s: %s must be a number, not %r" % (path, k, v))
    return path, fits


FITS_FILE, FITS = _load_fits()


def check_fits():
    """Stop if fits.json names a parameter that does not exist."""
    if not FITS:
        return
    unknown = sorted(set(FITS) - set(PARAMS))
    if unknown:
        raise SystemExit(
            "%s: no parameter called %s (valid parameters: %s)"
            % (FITS_FILE, ", ".join(unknown), ", ".join(sorted(PARAMS)))
        )
    print(
        "fits from %s: %s"
        % (FITS_FILE, ", ".join("%s %g" % kv for kv in sorted(FITS.items())))
    )


def param(name, value, comment, unit="mm"):
    """Declare a design parameter: a number or expression of prior parameters."""
    if name in FITS:
        value = FITS[name]
    if isinstance(value, Sym):
        PARAMS[name] = {
            "expression": value.e,
            "deps": sorted(value.names),
            "comment": comment,
            "unit": None,
        }
        v = value.v
    else:
        PARAMS[name] = {
            "expression": _num(value) + (" mm" if unit == "mm" else ""),
            "deps": [],
            "comment": comment,
            "unit": None if unit == "mm" else unit,
        }
        v = float(value)
    return Sym(v, name, [name])


def r4(v):
    v = round(float(v), 4)
    return 0.0 if v == 0 else v


# -------------------------------------------------------------- one design
class Part:
    """One SolidCraft design: a list of commands, written to build/<name>.json."""

    def __init__(self, name, title, colour, opacity=None, hardware=False):
        self.name, self.title, self.colour = name, title, colour
        self.opacity, self.hardware = opacity, hardware
        self.cmds = []
        self.plane = "XZ"
        self.made = False
        self.used = set()
        self.taken = set()
        self.circles = 0

    def X(self, v):
        if isinstance(v, Sym):
            self.used |= v.names
            return v.e
        return r4(v)

    def _conv(self, v):
        if isinstance(v, Sym):
            return self.X(v)
        if isinstance(v, (list, tuple)):
            return [self._conv(x) for x in v]
        if isinstance(v, dict):
            return {k: self._conv(x) for k, x in v.items()}
        return v

    def _name(self, name):
        n, k = name, 1
        while n in self.taken:
            k += 1
            n = "%s %d" % (name, k)
        self.taken.update((n, n + " sketch"))
        return n

    # -- sketching ---------------------------------------------------------
    def _m(self, p):
        if self.plane == "XZ":
            return [r4(p[0]), r4(-p[1])]
        return [r4(p[0]), r4(p[1])]

    def _sketch(self, plane, offset, name):
        self.plane = plane
        self.circles = 0
        self.cmds.append({
            "command": "sketch.create",
            "params": {"plane": plane, "offset": self.X(offset), "name": name + " sketch"},
        })

    def _loop(self, segs):
        run = []
        for s in segs:
            if s[0] == "L":
                if not run:
                    run = [self._m(s[1])]
                run.append(self._m(s[2]))
            else:
                if run:
                    self.cmds.append({"command": "sketch.line", "params": {"points": run}})
                    run = []
                self.cmds.append({
                    "command": "sketch.arc.three_point",
                    "params": {
                        "start": self._m(s[1]),
                        "through": self._m(s[2]),
                        "end": self._m(s[3]),
                    },
                })
        if run:
            self.cmds.append({"command": "sketch.line", "params": {"points": run}})

    def _circle(self, c, d):
        self.circles += 1
        self.cmds.append({
            "command": "sketch.circle.center",
            "params": {"center": self._m(c), "diameter": r4(d)},
        })
        if isinstance(d, Sym):
            self.cmds.append({
                "command": "sketch.dimension",
                "params": {
                    "entities": ["c%d" % self.circles],
                    "type": "diameter",
                    "value": self.X(d),
                },
            })

    def _extrude(self, dist, op, name, direction, extra=None, body_name=None):
        self.cmds.append({"command": "sketch.finish", "params": {}})
        p = {"operation": op, "direction": direction, "name": name}
        if dist is None:
            p["through_all"] = True
        else:
            p["distance"] = self.X(dist)
        if op == "new":
            p["body_name"] = body_name or self.title
        if extra:
            p.update(extra)
        self.cmds.append({"command": "solid.extrude", "params": p})

    def _op(self, body=None):
        if body:
            return "new"
        if self.made:
            return "join"
        self.made = True
        return "new"

    # -- features ----------------------------------------------------------
    def prism(self, plane, offset, loops, dist, name, direction="positive",
              holes=(), extra=None, body=None):
        if not isinstance(loops, dict):
            loops = {name: loops}
        for i, (nm, lp) in enumerate(loops.items()):
            nm = self._name(nm)
            self._sketch(plane, offset, nm)
            self._loop(lp)
            if i == 0:
                for c, d in holes:
                    self._circle(c, d)
            op = "new" if (body and i == 0) else self._op()
            self._extrude(dist, op, nm, direction, extra, body_name=body if i == 0 else None)

    def disc(self, plane, offset, c, d, dist, name, direction="positive",
             hole=None, taper=None, body=None):
        name = self._name(name)
        self._sketch(plane, offset, name)
        self._circle(c, d)
        if hole:
            self._circle(c, hole)
        extra = {"taper": taper} if taper is not None else None
        self._extrude(dist, self._op(body), name, direction, extra, body_name=body)

    def cut(self, plane, offset, loops, dist, name, direction="positive", extra=None, targets=None):
        if loops and isinstance(loops[0][0], str):
            loops = [loops]
        name = self._name(name)
        self._sketch(plane, offset, name)
        for lp in loops:
            self._loop(lp)
        ex = dict(extra or {})
        if targets:
            ex["targets"] = list(targets)
        self._extrude(dist, "cut", name, direction, ex or None)

    def hole(self, plane, offset, centres, d, depth, name, direction="positive",
             taper=None, targets=None):
        if centres and not isinstance(centres[0], (list, tuple)):
            centres = [centres]
        name = self._name(name)
        self._sketch(plane, offset, name)
        for c in centres:
            self._circle(c, d)
        extra = {}
        if taper is not None:
            extra["taper"] = taper
        if targets:
            extra["targets"] = list(targets)
        self._extrude(depth, "cut", name, direction, extra or None)

    def revolve(self, plane, offset, profile, axis, name, angle=None, angle2=None,
                body=None, operation=None, targets=None):
        name = self._name(name)
        self._sketch(plane, offset, name)
        self._loop(profile)
        self.raw("sketch.finish")
        op = operation or self._op(body)
        params = {"axis": axis, "operation": op, "name": name}
        if op == "new":
            params["body_name"] = body or self.title
        if angle is not None:
            params["angle"] = angle
        if angle2 is not None:
            params["angle2"] = angle2
        if targets:
            params["targets"] = list(targets)
        self.raw("solid.revolve", **params)

    def loft(self, plane, sections, name, operation=None, body=None, targets=None):
        """Loft through parallel sketches.

        Each section is (offset, spec) where spec is one of:
          - list of (u, v) polygon points
          - ("loop", geo_segments)
          - ("ellipse", center, major_pt, minor_radius)
        """
        name = self._name(name)
        refs = []
        for k, (offset, spec) in enumerate(sections):
            sk = "%s section %d" % (name, k + 1)
            self.taken.add(sk)
            self.plane, self.circles = plane, 0
            self.cmds.append({
                "command": "sketch.create",
                "params": {"plane": plane, "offset": self.X(offset), "name": sk},
            })
            if isinstance(spec, tuple) and spec[0] == "ellipse":
                _, center, major_pt, minor_r = spec
                self.cmds.append({
                    "command": "sketch.ellipse",
                    "params": {
                        "center": self._m(center),
                        "major": self._m(major_pt),
                        "minor_radius": r4(minor_r),
                        "axes": False,
                    },
                })
            elif isinstance(spec, tuple) and spec[0] == "loop":
                self._loop(spec[1])
            else:
                pts = [self._m(p) for p in spec]
                self.cmds.append({
                    "command": "sketch.line",
                    "params": {"points": pts + [pts[0]]},
                })
            self.cmds.append({"command": "sketch.finish", "params": {}})
            refs.append({"sketch": sk})
        op = operation or self._op(body)
        params = {"sections": refs, "operation": op, "name": name}
        if op == "new":
            params["body_name"] = body or self.title
        if targets:
            params["targets"] = list(targets)
        self.raw("solid.loft", **params)
        self.raw("browser.visibility", visible=False, items=[r["sketch"] for r in refs])

    def combine(self, target, tools, operation="join", name=None, keep_tools=False):
        params = {
            "target": target,
            "tools": list(tools),
            "operation": operation,
            "keep_tools": keep_tools,
        }
        if name:
            params["name"] = self._name(name)
        self.raw("solid.combine", **params)

    def fillet(self, edges, radius, name, body=None, tangent_chain=False):
        params = {
            "edges": [[r4(c) for c in pt] for pt in edges],
            "radius": self.X(radius),
            "tangent_chain": tangent_chain,
            "name": self._name(name),
        }
        if body:
            params["body"] = body
        self.raw("solid.fillet", **params)

    def raw(self, command, **params):
        self.cmds.append({"command": command, "params": self._conv(params)})

    # -- output ------------------------------------------------------------
    def parameters(self):
        need, todo = set(), list(self.used)
        while todo:
            n = todo.pop()
            if n not in need:
                need.add(n)
                todo.extend(PARAMS[n]["deps"])
        out = []
        for n, d in PARAMS.items():
            if n in need:
                p = {"name": n, "expression": d["expression"], "comment": d["comment"]}
                if d["unit"] is not None:
                    p["unit"] = d["unit"]
                out.append({"command": "parameters.add", "params": p})
        return out

    def save(self):
        with open(os.path.join(BUILD, self.name + ".json"), "w", encoding="utf-8") as f:
            json.dump({"commands": self.parameters() + self.cmds}, f, indent=1)

    def write(self, print_point=None, note="", copy_of=None):
        look = {"bodies": [self.title], "color": COLOURS[self.colour], "name": self.colour}
        if self.opacity is not None:
            look["opacity"] = self.opacity
        self.raw("appearance.assign", **look)
        if copy_of:
            COPIES[self.name] = copy_of
        elif print_point is not None and not self.hardware:
            self.raw("body.print_face", body=self.title, point=[r4(v) for v in print_point])
            self.raw(
                "file.export_stl",
                path="../../stl/%s.stl" % self.name,
                lay_on_print_faces=True,
                chord=0.01,
            )
        self.save()
        PARTS.append((self.name, self.title, note, self.hardware))
        LOOK[self.name] = self.colour
        OWNER[self.title] = self.name
