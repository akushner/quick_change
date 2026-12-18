"""2D outline helpers: closed profiles made of straight lines and true arcs.

A profile is a list of segments, each ("L", p0, p1) or ("A", p0, pm, p1)
where pm is a point on the arc between its ends. Consecutive segments share
their end point exactly, so the sketcher joins them into one loop.
"""
import math


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def _mul(a, k):
    return (a[0] * k, a[1] * k)


def _len(a):
    return math.hypot(a[0], a[1])


def _unit(a):
    n = _len(a)
    return (a[0] / n, a[1] / n)


def _left(d):
    return (-d[1], d[0])


def polar(c, r, deg):
    a = math.radians(deg)
    return (c[0] + r * math.cos(a), c[1] + r * math.sin(a))


def arc(c, r, a0, a1):
    """Arc about c from angle a0 to a1 (degrees, either sense)."""
    return ("A", polar(c, r, a0), polar(c, r, 0.5 * (a0 + a1)), polar(c, r, a1))


def circle_segs(c, r):
    """A full circle as two half arcs (used when a loop must join other loops)."""
    return [arc(c, r, 0, 180), arc(c, r, 180, 360)]


def _corner(prev, cur, nxt, r):
    """Tangent points and arc midpoint rounding the corner at cur with radius r."""
    u1 = _unit(_sub(prev, cur))
    u2 = _unit(_sub(nxt, cur))
    cosang = max(-1.0, min(1.0, u1[0] * u2[0] + u1[1] * u2[1]))
    ang = math.acos(cosang)
    if ang < 1e-6 or abs(ang - math.pi) < 1e-6:
        return None
    t = r / math.tan(ang / 2)
    a = _add(cur, _mul(u1, t))
    b = _add(cur, _mul(u2, t))
    bis = _unit(_add(u1, u2))
    c = _add(cur, _mul(bis, r / math.sin(ang / 2)))
    m = _add(c, _mul(_unit(_sub(cur, c)), r))
    return a, m, b, c


def rounded(pts, radii=0.0):
    """Closed polygon with each corner rounded (radii: one number or one per corner)."""
    n = len(pts)
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * n
    corners = []
    for i in range(n):
        r = radii[i]
        if r and r > 0:
            c = _corner(pts[i - 1], pts[i], pts[(i + 1) % n], r)
            corners.append(c if c else None)
        else:
            corners.append(None)
    segs = []
    for i in range(n):
        c0, c1 = corners[i], corners[(i + 1) % n]
        start = c0[2] if c0 else pts[i]
        end = c1[0] if c1 else pts[(i + 1) % n]
        if c0:
            segs.append(("A", c0[0], c0[1], c0[2]))
        if _len(_sub(end, start)) > 1e-9:
            segs.append(("L", start, end))
    # rotate so the loop starts on a line, and re-chain shared end points
    return _chain(segs)


def _chain(segs):
    out = []
    for s in segs:
        if out:
            prev_end = out[-1][-1]
            s = (s[0], prev_end) + tuple(s[2:])
        out.append(s)
    first = out[0]
    out[-1] = tuple(out[-1][:-1]) + (first[1],)
    return out


def _centre_line(pts, radii):
    """Open polyline with rounded interior corners -> list of elements.

    Elements: ("L", p0, p1) or ("C", p0, p1, centre, radius, turn) with turn
    +1 for a left (counter-clockwise) bend and -1 for a right bend.
    """
    n = len(pts)
    if not isinstance(radii, (list, tuple)):
        radii = [0.0] + [radii] * (n - 2) + [0.0]
    els = []
    cur = pts[0]
    for i in range(1, n - 1):
        r = radii[i]
        c = _corner(pts[i - 1], pts[i], pts[i + 1], r) if r else None
        if not c:
            els.append(("L", cur, pts[i]))
            cur = pts[i]
            continue
        a, m, b, ctr = c
        if _len(_sub(a, cur)) > 1e-9:
            els.append(("L", cur, a))
        d1 = _sub(pts[i], pts[i - 1])
        d2 = _sub(pts[i + 1], pts[i])
        turn = 1.0 if d1[0] * d2[1] - d1[1] * d2[0] > 0 else -1.0
        els.append(("C", a, b, ctr, r, turn))
        cur = b
    els.append(("L", cur, pts[-1]))
    return els


def _offset_el(el, h):
    """Element shifted h to its left (h < 0: to its right)."""
    if el[0] == "L":
        nrm = _left(_unit(_sub(el[2], el[1])))
        return ("L", _add(el[1], _mul(nrm, h)), _add(el[2], _mul(nrm, h)))
    _, a, b, c, r, turn = el
    rr = r - turn * h
    if rr <= 1e-6:
        raise ValueError("bend radius %.2f too tight for half width %.2f" % (r, abs(h)))
    pa = _add(c, _mul(_unit(_sub(a, c)), rr))
    pb = _add(c, _mul(_unit(_sub(b, c)), rr))
    return ("C", pa, pb, c, rr, turn)


def _arc_mid(a, b, c, r, turn):
    a0 = math.atan2(a[1] - c[1], a[0] - c[0])
    a1 = math.atan2(b[1] - c[1], b[0] - c[0])
    d = a1 - a0
    if turn > 0:
        while d <= 0:
            d += 2 * math.pi
    else:
        while d >= 0:
            d -= 2 * math.pi
    am = a0 + d / 2
    return (c[0] + r * math.cos(am), c[1] + r * math.sin(am))


def _to_seg(el, reverse=False):
    if el[0] == "L":
        return ("L", el[2], el[1]) if reverse else ("L", el[1], el[2])
    _, a, b, c, r, turn = el
    m = _arc_mid(a, b, c, r, turn)
    return ("A", b, m, a) if reverse else ("A", a, m, b)


def bar(pts, width, radii=0.0, caps=("round", "round"), width_end=None):
    """Outline of a bar of the given width along a (rounded) polyline.

    caps: "round" or "flat" for the start and the end. width_end tapers a
    straight two-point bar from width to width_end.
    """
    if width_end is not None and len(pts) == 2:
        return tapered(pts[0], width / 2, pts[1], width_end / 2)
    els = _centre_line(pts, radii)
    h = width / 2
    left = [_offset_el(e, h) for e in els]
    right = [_offset_el(e, -h) for e in els]
    segs = [_to_seg(e) for e in left]
    d_end = _unit(_sub(pts[-1], pts[-2]))
    l_end, r_end = left[-1][2], right[-1][2]
    if caps[1] == "round":
        segs.append(("A", l_end, _add(pts[-1], _mul(d_end, h)), r_end))
    else:
        segs.append(("L", l_end, r_end))
    segs += [_to_seg(e, reverse=True) for e in reversed(right)]
    d_start = _unit(_sub(pts[0], pts[1]))
    l_start, r_start = left[0][1], right[0][1]
    if caps[0] == "round":
        segs.append(("A", r_start, _add(pts[0], _mul(d_start, h)), l_start))
    else:
        segs.append(("L", r_start, l_start))
    return _chain(segs)


def tapered(c0, r0, c1, r1):
    """Hull of two circles: a link with round ends of different radii."""
    d = _sub(c1, c0)
    dist = _len(d)
    base = math.degrees(math.atan2(d[1], d[0]))
    beta = math.degrees(math.asin((r0 - r1) / dist))
    # upper tangent leaves each circle at base + 90 - beta, lower at base - 90 + beta
    up, lo = base + 90 - beta, base - 90 + beta
    p0u, p1u = polar(c0, r0, up), polar(c1, r1, up)
    p0l, p1l = polar(c0, r0, lo), polar(c1, r1, lo)
    segs = [
        ("L", p0u, p1u),
        ("A", p1u, polar(c1, r1, base), p1l),
        ("L", p1l, p0l),
        ("A", p0l, polar(c0, r0, base + 180), p0u),
    ]
    return _chain(segs)


def rect(a, b, r=0.0):
    x0, x1 = min(a[0], b[0]), max(a[0], b[0])
    y0, y1 = min(a[1], b[1]), max(a[1], b[1])
    return rounded([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], r)


def arc_band(c, r_in, r_out, a0, a1, round_ends=True):
    """Annular sector about c between two radii, from angle a0 to a1 (degrees)."""
    rm = 0.5 * (r_in + r_out)
    h = 0.5 * (r_out - r_in)
    o0, o1 = polar(c, r_out, a0), polar(c, r_out, a1)
    i0, i1 = polar(c, r_in, a0), polar(c, r_in, a1)
    segs = [("A", o0, polar(c, r_out, 0.5 * (a0 + a1)), o1)]
    sgn = 1.0 if a1 > a0 else -1.0
    if round_ends:
        e1 = polar(polar(c, rm, a1), h, a1 + sgn * 90)
        segs.append(("A", o1, e1, i1))
    else:
        segs.append(("L", o1, i1))
    segs.append(("A", i1, polar(c, r_in, 0.5 * (a0 + a1)), i0))
    if round_ends:
        e0 = polar(polar(c, rm, a0), h, a0 - sgn * 90)
        segs.append(("A", i0, e0, o0))
    else:
        segs.append(("L", i0, o0))
    return _chain(segs)


def bbox(segs):
    xs, ys = [], []
    for s in segs:
        for p in s[1:]:
            xs.append(p[0])
            ys.append(p[1])
    return min(xs), min(ys), max(xs), max(ys)


def double_d(c, r, across_flats, ang=0.0):
    """Circle of radius r with two flats across_flats apart, flats parallel to ang (deg)."""
    h = across_flats / 2
    half = math.degrees(math.acos(h / r))
    # flats lie at +-h along the direction ang + 90
    a_top = ang + 90
    p1 = polar(c, r, a_top - half)
    p2 = polar(c, r, a_top + half)
    p3 = polar(c, r, a_top + 180 - half)
    p4 = polar(c, r, a_top + 180 + half)
    segs = [
        ("L", p1, p2),
        ("A", p2, polar(c, r, ang + 180), p3),
        ("L", p3, p4),
        ("A", p4, polar(c, r, ang), p1),
    ]
    return _chain(segs)


def segment(c, r, cut, ang=0.0):
    """Circle of radius r with one flat: everything beyond `cut` along direction ang removed."""
    half = math.degrees(math.acos(cut / r))
    p1 = polar(c, r, ang + half)
    p2 = polar(c, r, ang - half)
    return _chain([("A", p1, polar(c, r, ang + 180), p2), ("L", p2, p1)])


def _line_circle(a, e, c, rad, toward):
    """Point a + t e on the circle (c, rad) nearest to `toward`."""
    f = _sub(a, c)
    b = 2 * (f[0] * e[0] + f[1] * e[1])
    cc = f[0] * f[0] + f[1] * f[1] - rad * rad
    disc = b * b - 4 * cc
    if disc < 0:
        raise ValueError("fillet does not reach the eye")
    sols = [(-b + math.sqrt(disc)) / 2, (-b - math.sqrt(disc)) / 2]
    pts = [_add(a, _mul(e, t)) for t in sols]
    return min(pts, key=lambda p: _len(_sub(p, toward)))


def dogbone(c0, r0, c1, r1, w0, w1=None, fillet=3.0):
    """Link with round eyes (radii r0, r1) joined by a bar (width w0 -> w1), filleted."""
    if w1 is None:
        w1 = w0
    if w0 / 2 >= r0 - 0.05 or w1 / 2 >= r1 - 0.05:
        return tapered(c0, r0, c1, r1)
    d = _unit(_sub(c1, c0))
    sides = []
    for sgn in (1.0, -1.0):
        n = _mul(_left(d), sgn)
        a = _add(c0, _mul(n, w0 / 2))
        b = _add(c1, _mul(n, w1 / 2))
        e = _unit(_sub(b, a))
        m = _mul(_left(e), sgn)                 # away from the axis
        if m[0] * n[0] + m[1] * n[1] < 0:
            m = _mul(m, -1.0)
        a2 = _add(a, _mul(m, fillet))
        f0 = _line_circle(a2, e, c0, r0 + fillet, c1)
        f1 = _line_circle(a2, e, c1, r1 + fillet, c0)
        t0 = _add(c0, _mul(_unit(_sub(f0, c0)), r0))    # on eye 0
        l0 = _sub(f0, _mul(m, fillet))                  # on the bar edge
        l1 = _sub(f1, _mul(m, fillet))
        t1 = _add(c1, _mul(_unit(_sub(f1, c1)), r1))    # on eye 1
        mid0 = _add(f0, _mul(_unit(_add(_sub(t0, f0), _sub(l0, f0))), fillet))
        mid1 = _add(f1, _mul(_unit(_add(_sub(t1, f1), _sub(l1, f1))), fillet))
        sides.append((t0, mid0, l0, l1, mid1, t1))
    (t0u, m0u, l0u, l1u, m1u, t1u), (t0l, m0l, l0l, l1l, m1l, t1l) = sides
    segs = [
        ("A", t0u, m0u, l0u), ("L", l0u, l1u), ("A", l1u, m1u, t1u),
        ("A", t1u, _add(c1, _mul(d, r1)), t1l),
        ("A", t1l, m1l, l1l), ("L", l1l, l0l), ("A", l0l, m0l, t0l),
        ("A", t0l, _sub(c0, _mul(d, r0)), t0u),
    ]
    return _chain(segs)
