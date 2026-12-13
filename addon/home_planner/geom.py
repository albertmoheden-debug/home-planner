# SPDX-License-Identifier: GPL-3.0-or-later
"""Plain 2D/3D geometry used by walls, collisions and measuring. No bpy import."""

import math

EPS = 1e-9


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def mul(a, s):
    return (a[0] * s, a[1] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def length(a):
    return math.hypot(a[0], a[1])


def norm(a):
    n = length(a)
    if n < EPS:
        raise ValueError("zero length vector")
    return (a[0] / n, a[1] / n)


def left_normal(d):
    return (-d[1], d[0])


def line_intersection(p, d, q, e):
    """Intersection of lines p + t*d and q + s*e, or None if parallel."""
    den = cross(d, e)
    if abs(den) < 1e-12:
        return None
    t = cross(sub(q, p), e) / den
    return add(p, mul(d, t))


def polygon_area(pts):
    """Signed area, positive for counter-clockwise."""
    a = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        a += x1 * y2 - x2 * y1
    return a / 2.0


def polygon_centroid(pts):
    a = polygon_area(pts)
    if abs(a) < EPS:
        n = len(pts)
        return (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n)
    cx = cy = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        f = x1 * y2 - x2 * y1
        cx += (x1 + x2) * f
        cy += (y1 + y2) * f
    return (cx / (6 * a), cy / (6 * a))


def point_in_polygon(p, pts):
    x, y = p
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-300) + xi:
            inside = not inside
        j = i
    return inside


# --- convex polygon tests (separating axis theorem) ---------------------------------

def _axes(poly):
    for i in range(len(poly)):
        e = sub(poly[(i + 1) % len(poly)], poly[i])
        if length(e) > EPS:
            yield norm(left_normal(e))


def _project(poly, axis):
    vals = [dot(p, axis) for p in poly]
    return min(vals), max(vals)


def convex_overlap_depth(a, b):
    """Penetration depth of two convex polygons (0 or negative = not overlapping).

    Returns the smallest overlap over all separating axes. A positive value means the
    shapes overlap by at least that much along every axis.
    """
    depth = math.inf
    for axis in list(_axes(a)) + list(_axes(b)):
        a0, a1 = _project(a, axis)
        b0, b1 = _project(b, axis)
        o = min(a1, b1) - max(a0, b0)
        if o < depth:
            depth = o
        if depth <= 0:
            return depth
    return depth


def point_segment_distance(p, a, b):
    ab = sub(b, a)
    L2 = dot(ab, ab)
    if L2 < EPS:
        return length(sub(p, a))
    t = max(0.0, min(1.0, dot(sub(p, a), ab) / L2))
    return length(sub(p, add(a, mul(ab, t))))


def convex_gap(a, b):
    """Shortest distance between two convex polygons (0 if they touch or overlap)."""
    if convex_overlap_depth(a, b) >= 0:
        return 0.0
    best = math.inf
    for P, Q in ((a, b), (b, a)):
        for p in P:
            for i in range(len(Q)):
                best = min(best, point_segment_distance(p, Q[i], Q[(i + 1) % len(Q)]))
    return best


def interval_overlap(a0, a1, b0, b1):
    return min(a1, b1) - max(a0, b0)


# --- walls ------------------------------------------------------------------------

def wall_offsets(thickness, align):
    """Distances of the left and right wall faces from the drawn line (left positive)."""
    if align == "center":
        return thickness / 2.0, -thickness / 2.0
    if align == "left":      # drawn line is the left face, wall extends to the right
        return 0.0, -thickness
    if align == "right":     # drawn line is the right face, wall extends to the left
        return thickness, 0.0
    raise ValueError("align must be 'center', 'left' or 'right'")


def wall_segments(points, closed):
    n = len(points)
    if n < 2:
        raise ValueError("a wall needs at least two points")
    count = n if closed else n - 1
    return [(points[i], points[(i + 1) % n]) for i in range(count)]


def wall_corners(points, closed, thickness, align="center"):
    """For each segment return (left_start, left_end, right_start, right_end), mitered."""
    segs = wall_segments(points, closed)
    oL, oR = wall_offsets(thickness, align)
    dirs = [norm(sub(b, a)) for a, b in segs]
    out = []
    for i, (a, b) in enumerate(segs):
        d = dirs[i]
        n = left_normal(d)
        res = []
        for off in (oL, oR):
            start = add(a, mul(n, off))
            end = add(b, mul(n, off))
            has_prev = closed or i > 0
            has_next = closed or i < len(segs) - 1
            if has_prev:
                j = (i - 1) % len(segs)
                pd = dirs[j]
                pa = segs[j][0]
                p = line_intersection(add(pa, mul(left_normal(pd), off)), pd, start, d)
                if p is not None and length(sub(p, a)) < 5 * thickness + 1e-9:
                    start = p
            if has_next:
                k = (i + 1) % len(segs)
                nd = dirs[k]
                na = segs[k][0]
                p = line_intersection(end, d, add(na, mul(left_normal(nd), off)), nd)
                if p is not None and length(sub(p, b)) < 5 * thickness + 1e-9:
                    end = p
            res.append((start, end))
        (ls, le), (rs, re) = res
        out.append((ls, le, rs, re))
    return out


def wall_pieces(points, closed, thickness, height, align="center", openings=()):
    """Split a wall polyline into solid boxes, leaving holes for openings.

    openings: dicts with segment, offset (from segment start, along the drawn line),
    width, height and sill (bottom). All in the same unit as points.
    Returns a list of (footprint quad [4 points], z0, z1, segment index).
    """
    segs = wall_segments(points, closed)
    corners = wall_corners(points, closed, thickness, align)
    oL, oR = wall_offsets(thickness, align)
    pieces = []
    for i, (a, b) in enumerate(segs):
        L = length(sub(b, a))
        d = norm(sub(b, a))
        n = left_normal(d)
        ls, le, rs, re = corners[i]

        def at(s, side):
            if s <= 1e-9:
                return ls if side == "L" else rs
            if s >= L - 1e-9:
                return le if side == "L" else re
            base = add(a, mul(d, s))
            return add(base, mul(n, oL if side == "L" else oR))

        ops = sorted((o for o in openings if o["segment"] == i), key=lambda o: o["offset"])
        cuts = []
        last = 0.0
        for o in ops:
            s0, s1 = o["offset"], o["offset"] + o["width"]
            if s0 < last - 1e-9 or s1 > L + 1e-9 or s0 < -1e-9:
                raise ValueError("opening on segment %d does not fit (%.3f-%.3f of %.3f)" % (i, s0, s1, L))
            if s0 > last:
                cuts.append((last, s0, 0.0, height))
            sill = o.get("sill", 0.0)
            top = sill + o["height"]
            if sill > 1e-9:
                cuts.append((s0, s1, 0.0, sill))
            if top < height - 1e-9:
                cuts.append((s0, s1, top, height))
            last = s1
        if last < L:
            cuts.append((last, L, 0.0, height))
        for s0, s1, z0, z1 in cuts:
            quad = [at(s0, "L"), at(s1, "L"), at(s1, "R"), at(s0, "R")]
            pieces.append((quad, z0, z1, i))
    return pieces


def segment_report(points, closed, thickness, align="center"):
    """Lengths of each segment: drawn line, left face and right face."""
    corners = wall_corners(points, closed, thickness, align)
    rep = []
    for i, (a, b) in enumerate(wall_segments(points, closed)):
        ls, le, rs, re = corners[i]
        rep.append({
            "segment": i,
            "line": length(sub(b, a)),
            "left_face": length(sub(le, ls)),
            "right_face": length(sub(re, rs)),
        })
    return rep


def segments_cross(p, q, a, b):
    """True when segment p-q properly crosses segment a-b (touching ends do not count)."""
    d1 = cross(sub(b, a), sub(p, a))
    d2 = cross(sub(b, a), sub(q, a))
    d3 = cross(sub(q, p), sub(a, p))
    d4 = cross(sub(q, p), sub(b, p))
    return d1 * d2 < -1e-12 and d3 * d4 < -1e-12
