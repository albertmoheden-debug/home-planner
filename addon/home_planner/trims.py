# SPDX-License-Identifier: GPL-3.0-or-later
"""Skirting and ceiling trim: a Geometry Nodes profile ('HP Trim v1') along a room's walls.

Who decides what:
- WHERE: Python. The trim follows the room's floor outline (the inside faces of the
  walls) and stops at openings that reach it: door openings and their architraves for
  skirting, openings that reach the ceiling for ceiling trim. It is rebuilt by itself
  when doors, windows or wall openings change.
- HOW IT LOOKS: the node group's inputs (profile, height, thickness, material), from a
  house style ('Skirting' or 'Ceiling trim') and the trim's own values.

The object's mesh holds the outline as thin strips on the floor: every point has
'hp_miter' (the direction into the room, scaled so corners stay exactly as thick as the
rest) and 'hp_inner' (1 on the room side of the strip). The nodes push the room side out by
the thickness and extrude the strip up.
"""

import math

import bpy
from mathutils import Vector

from . import geom, gn, parts, util, walls
from . import naming as N
from .util import HPError

GROUP = "HP Trim v1"
MODIFIER = "HP Trim"
P_TRIM = "hp_trim"              # JSON: room, where ('floor' or 'ceiling'), ceiling_cm, style, overrides
P_STYLES = "hp_trim_styles"
DEFAULT_STYLE = "Skirting"
CEILING_STYLE = "Ceiling trim"
PROFILES = ("Flat", "Stepped", "Rounded")
FLOOR_REACH = 0.3               # openings starting lower than this (metres) cut the skirting
CEILING_REACH = 0.15            # openings reaching this close to the ceiling cut the ceiling trim

STYLE_PARAMS = {
    "profile": ("Profile", "menu"),
    "height_cm": ("Height", 0.01),
    "thickness_cm": ("Thickness", 0.01),
    "material": ("Material", "material"),
}
DEFAULT_STYLE_VALUES = {"profile": "Flat", "height_cm": 7.0, "thickness_cm": 1.2, "material": "MAT Trim White"}
BUILT_IN = {DEFAULT_STYLE: {}, CEILING_STYLE: {"profile": "Stepped", "height_cm": 4.5, "thickness_cm": 2.0}}

KIND = parts.Kind("trim", "Trim", GROUP, MODIFIER, P_TRIM, P_STYLES, DEFAULT_STYLE, STYLE_PARAMS,
                  DEFAULT_STYLE_VALUES, menus={"profile": PROFILES}, words=("skirting", "trim"),
                  style_defaults=BUILT_IN)


# --- the node group ------------------------------------------------------------------------

def build_group():
    t = gn.Tree(GROUP)
    base = t.group_input_geometry()
    t.input("Profile", "NodeSocketMenu", desc="Cross-section of the trim")
    H = t.input("Height", "NodeSocketFloat", 0.07, 0.005, 0.5, "DISTANCE")
    T = t.input("Thickness", "NodeSocketFloat", 0.012, 0.002, 0.1, "DISTANCE")
    AC = t.input("At Ceiling", "NodeSocketBool", False)
    CH = t.input("Ceiling Height", "NodeSocketFloat", 2.4, 1.5, 6.0, "DISTANCE")
    M = t.input("Material", "NodeSocketMaterial")
    miter = t.attribute("hp_miter", "FLOAT_VECTOR")
    inner = t.attribute("hp_inner", "FLOAT")
    out_dir = t.vscale(miter, inner)

    def ribbon(thick, height, z):
        strip = t.offset_points(base, t.vscale(out_dir, thick))
        return t.move(t.extrude(strip, "FACES", (0.0, 0.0, 1.0), height), (0.0, 0.0, z))

    flat = ribbon(T, H, 0.0)
    stepped = t.join(ribbon(T, t.mul(H, 0.75), 0.0), ribbon(t.mul(T, 0.5), t.mul(H, 0.25), t.mul(H, 0.75)))
    # rounded: a quarter round of radius R on the top edge, in four steps
    R = t.math("MINIMUM", T, t.mul(H, 0.5))
    body_h = t.sub(H, R)
    steps = [ribbon(T, body_h, 0.0)]
    for k in range(4):
        c = math.sqrt(1.0 - ((k + 0.5) / 4.0) ** 2)
        steps.append(ribbon(t.sub(T, t.mul(R, 1.0 - c)), t.mul(R, 0.25), t.add(body_h, t.mul(R, 0.25 * k))))
    rounded = t.join(*steps)
    geo = t.pick(t.menu_index("Profile", list(PROFILES)), [flat, stepped, rounded])
    # at the ceiling: upside down, hanging from the ceiling height
    geo = t.gswitch(AC, geo, t.move(geo, (0.0, 0.0, CH), scale=(1.0, 1.0, -1.0)))
    return t.output(t.material(geo, M))


def group():
    ng = bpy.data.node_groups.get(GROUP)
    return ng if ng is not None else build_group()


def _materials():
    util.material("MAT Trim White", util.hex_color("#f2f0eb"), 0.4).use_fake_user = True


# --- where the trim runs -----------------------------------------------------------------------

def _architrave_reach(wall_name, opening_id):
    """How far a door's architrave reaches past the opening's edge (metres), else 0."""
    from . import doors
    for o in doors.KIND.objects():
        d = util.get_json(o, doors.P_DOOR)
        if d.get("wall") == wall_name and d.get("opening") == opening_id:
            mod = doors.KIND.mod(o)
            return max(0.0, gn.get_input(mod, "Architrave Width") - gn.get_input(mod, "Frame Width") / 2.0)
    return 0.0


def _cuts(z0, z1):
    """Openings whose height range overlaps z0..z1 (metres above the floor), as rectangles:
    (start point, direction, normal, u range, v range) in the wall's plan coordinates."""
    out = []
    for wo in bpy.data.objects:
        wd = util.get_json(wo, N.P_WALL) if wo.get(N.P_KIND) == "wall" else None
        if not wd:
            continue
        for op in wd.get("openings", []):
            lo = op.get("sill_cm", 0.0) * util.CM
            hi = lo + op["height_cm"] * util.CM
            if hi <= z0 or lo >= z1:
                continue
            _w, _d, a, direction, normal, c_off = walls.segment_frame(wo.name, op["segment"])
            extra = _architrave_reach(wo.name, op.get("id")) + 0.002
            u = (op["offset_cm"] * util.CM - extra, (op["offset_cm"] + op["width_cm"]) * util.CM + extra)
            half = wd["thickness_cm"] * util.CM / 2.0 + 0.05
            out.append((a, direction, normal, u, (c_off - half, c_off + half)))
    return out


def _clip(p0, p1, rect):
    """The part of segment p0-p1 inside rect, as (t_in, t_out), or None (Liang-Barsky)."""
    a, du, dv, (ulo, uhi), (vlo, vhi) = rect
    r0 = geom.sub(p0, a)
    d = geom.sub(p1, p0)
    t0, t1 = 0.0, 1.0
    for axis, lo, hi in ((du, ulo, uhi), (dv, vlo, vhi)):
        s0 = r0[0] * axis[0] + r0[1] * axis[1]
        ds = d[0] * axis[0] + d[1] * axis[1]
        if abs(ds) < 1e-12:
            if s0 < lo or s0 > hi:
                return None
            continue
        ta, tb = (lo - s0) / ds, (hi - s0) / ds
        if ta > tb:
            ta, tb = tb, ta
        t0, t1 = max(t0, ta), min(t1, tb)
        if t0 >= t1:
            return None
    return t0, t1


def _keep(p0, p1, cuts):
    """Pieces (t_a, t_b) of the segment p0-p1 that no cut covers."""
    pieces = [(0.0, 1.0)]
    for rect in cuts:
        c = _clip(p0, p1, rect)
        if c is None:
            continue
        nxt = []
        for a, b in pieces:
            if c[1] <= a or c[0] >= b:
                nxt.append((a, b))
                continue
            if c[0] > a:
                nxt.append((a, c[0]))
            if c[1] < b:
                nxt.append((c[1], b))
        pieces = nxt
    length = math.dist(p0, p1)
    return [(a, b) for a, b in pieces if (b - a) * length > 0.01]


def _hand_built_walls():
    """One BVH of the hand-built walls (adopt_house), or None in a house Home Planner built."""
    from mathutils.bvhtree import BVHTree
    obs = [o for o in bpy.data.objects if o.type == "MESH" and o.get("hp_wall_surface") and o.get("hp_obstacle")
           and o.get(N.P_KIND) != "wall" and o.visible_get()]
    if not obs:
        return None
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for o in obs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = o.matrix_world
        b = len(verts)
        verts += [mw @ v.co for v in me.vertices]
        polys += [tuple(b + i for i in p.vertices) for p in me.polygons]
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys) if polys else None


GAP_STEP = 0.02     # metres between the rays that look for the wall behind the trim
GAP_REACH = 0.25    # no wall this close behind the room's edge: a door or a passage
GAP_MIN = 0.2       # shorter misses are corners and seams, not openings


def _hand_built_gaps(p0, p1, inward, z, tree):
    """Where a hand-built wall has an opening along the room edge p0-p1 at height z, as
    (t_a, t_b) pieces of the edge. Rays go from just inside the room towards the wall."""
    length = math.dist(p0, p1)
    n = max(2, int(length / GAP_STEP))
    back = Vector((-inward[0], -inward[1], 0.0))
    miss = []
    for k in range(n + 1):
        t = k / n
        x = p0[0] + (p1[0] - p0[0]) * t + inward[0] * 0.03
        y = p0[1] + (p1[1] - p0[1]) * t + inward[1] * 0.03
        miss.append(tree.ray_cast(Vector((x, y, z)), back, GAP_REACH)[0] is None)
    out, start = [], None
    for k, m in enumerate(miss + [False]):
        if m and start is None:
            start = k
        elif not m and start is not None:
            ta, tb = max(0.0, (start - 0.5) / n), min(1.0, (k - 0.5) / n)
            if (tb - ta) * length >= GAP_MIN:
                out.append((ta, tb))
            start = None
    return out


def _minus(pieces, gaps):
    for ga, gb in gaps:
        nxt = []
        for a, b in pieces:
            if gb <= a or ga >= b:
                nxt.append((a, b))
                continue
            if ga > a:
                nxt.append((a, ga))
            if gb < b:
                nxt.append((gb, b))
        pieces = nxt
    return pieces


def _outline(room, where, ceiling):
    """Points (x, y), miter vectors and runs (lists of point indices) for a room's trim."""
    poly = walls.room_polygon(room)
    if len(poly) > 2 and math.dist(poly[0], poly[-1]) < 1e-6:
        poly = poly[:-1]
    n = len(poly)
    ccw = geom.polygon_area(poly) > 0
    normals = []
    for i in range(n):
        d = geom.norm(geom.sub(poly[(i + 1) % n], poly[i]))
        left = geom.left_normal(d)
        normals.append(left if ccw else (-left[0], -left[1]))
    cuts = _cuts(0.0, FLOOR_REACH) if where == "floor" else _cuts(ceiling - CEILING_REACH, ceiling + 1.0)
    keep = [_keep(poly[i], poly[(i + 1) % n], cuts) for i in range(n)]
    tree = _hand_built_walls()
    if tree is not None:      # a hand-built house: its door holes are only in the wall meshes
        z = _floor_z(room) + (0.05 if where == "floor" else ceiling - 0.05)
        keep = [_minus(keep[i], _hand_built_gaps(poly[i], poly[(i + 1) % n], normals[i], z, tree))
                for i in range(n)]
        keep = [[(a, b) for a, b in k if (b - a) * math.dist(poly[i], poly[(i + 1) % n]) > 0.01]
                for i, k in enumerate(keep)]
    whole = [len(k) == 1 and k[0] == (0.0, 1.0) for k in keep]
    pts, miters, runs = [], [], []

    def corner(i):
        """Miter at polygon corner i (between edge i-1 and edge i)."""
        n1, n2 = normals[i - 1], normals[i]
        s = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
        if s < 1e-3:
            return n2
        return ((n1[0] + n2[0]) / s, (n1[1] + n2[1]) / s)

    def point(p, m):
        pts.append(p)
        miters.append(m)
        return len(pts) - 1

    corner_index = {}

    def at_corner(i):
        i %= n
        if i not in corner_index:
            corner_index[i] = point(poly[i], corner(i))
        return corner_index[i]

    for i in range(n):
        p0, p1 = poly[i], poly[(i + 1) % n]
        for a, b in keep[i]:
            # a corner is shared (and mitred) only when the trim runs on through it
            start = at_corner(i) if a == 0.0 and keep[i - 1] and keep[i - 1][-1][1] == 1.0 else \
                point(geom.add(p0, geom.mul(geom.sub(p1, p0), a)), normals[i])
            end = at_corner(i + 1) if b == 1.0 and keep[(i + 1) % n] and keep[(i + 1) % n][0][0] == 0.0 else \
                point(geom.add(p0, geom.mul(geom.sub(p1, p0), b)), normals[i])
            runs.append((start, end))
    return pts, miters, runs, all(whole)


def _mesh(name, pts, miters, runs, z):
    """Thin strips on the floor: an outer point and an inner point (same place) per outline
    point, one face per run. Faces point up."""
    verts, inner, mvec, faces = [], [], [], []
    for (x, y), m in zip(pts, miters):
        verts += [(x, y, z), (x, y, z)]
        inner += [0.0, 1.0]
        mvec += [(m[0], m[1], 0.0), (m[0], m[1], 0.0)]
    for s, e in runs:
        o0, i0, o1, i1 = 2 * s, 2 * s + 1, 2 * e, 2 * e + 1
        # the strip widens towards the miter; wind the face so its normal points up
        d = geom.sub(pts[e], pts[s])
        m = miters[s]
        up = d[0] * m[1] - d[1] * m[0] > 0
        faces.append((o0, o1, i1, i0) if up else (o0, i0, i1, o1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    a = me.attributes.new("hp_miter", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", [c for v in mvec for c in v])
    b = me.attributes.new("hp_inner", "FLOAT", "POINT")
    b.data.foreach_set("value", inner)
    return me


def _floor_z(room):
    o = next((x for x in bpy.data.objects if x.get(N.P_KIND) == "floor" and x.get(N.P_ROOM) == room), None)
    return o.matrix_world.translation.z if o is not None else 0.0


def _ceiling_cm(room):
    """The height of the room's walls: the most common height of the Home Planner walls."""
    hs = [util.get_json(o, N.P_WALL)["height_cm"] for o in bpy.data.objects
          if o.get(N.P_KIND) == "wall" and util.get_json(o, N.P_WALL)]
    return max(set(hs), key=hs.count) if hs else walls.DEFAULT_HEIGHT_CM


def _rebuild(o):
    d = util.get_json(o, P_TRIM)
    ceiling = d.get("ceiling_cm", walls.DEFAULT_HEIGHT_CM) * util.CM
    pts, miters, runs, _ = _outline(d["room"], d["where"], ceiling)
    old = o.data
    o.data = _mesh(old.name, pts, miters, runs, 0.0)
    if old.users == 0:
        bpy.data.meshes.remove(old)
    o.location = (0.0, 0.0, _floor_z(d["room"]))
    mod = KIND.mod(o)
    gn.set_input(mod, "At Ceiling", d["where"] == "ceiling")
    gn.set_input(mod, "Ceiling Height", ceiling)
    o.update_tag()
    return len(runs)


def refresh_all():
    """Rebuild every trim's outline (after doors, windows or openings changed)."""
    for o in KIND.objects():
        try:
            _rebuild(o)
        except HPError:
            pass       # the room is gone: check() reports it


parts.ON_CHANGE["trim"] = refresh_all


# --- commands --------------------------------------------------------------------------------

def _existing(room, where):
    return next((o for o in KIND.objects()
                 if util.get_json(o, P_TRIM).get("room") == room and util.get_json(o, P_TRIM).get("where") == where),
                None)


def _add(room, where, house_style, ceiling_cm, name, params):
    walls.room_polygon(room)          # the room must exist
    if _existing(room, where) is not None:
        raise HPError("'%s' already has %s. Change it with set_part."
                      % (room, "skirting" if where == "floor" else "ceiling trim"))
    _materials()
    label = name or N.item_name("Skirting" if where == "floor" else "Ceiling trim", room)
    o = bpy.data.objects.new(util.unique_object_name(label), bpy.data.meshes.new(label))
    util.get_collection("Trim", util.top(N.HOUSE)).objects.link(o)
    mod = o.modifiers.new(MODIFIER, "NODES")
    mod.node_group = group()
    d = {"room": room, "where": where, "style": house_style, "overrides": dict(params),
         "ceiling_cm": float(ceiling_cm if ceiling_cm is not None else _ceiling_cm(room))}
    util.set_json(o, P_TRIM, d)
    o[N.P_KIND] = "trim"
    o[N.P_ROOM] = room
    KIND.apply_style(o, d)
    _rebuild(o)
    o.lock_location = o.lock_rotation = o.lock_scale = (True, True, True)
    return o


def _add_many(room, where, house_style, ceiling_cm, name, params):
    KIND.validate(params)
    if room is not None:
        made = [_add(room, where, house_style, ceiling_cm, name, params)]
    else:
        made = [_add(r["room"], where, house_style, ceiling_cm, None, params) for r in walls.rooms()
                if _existing(r["room"], where) is None]
    bpy.context.view_layer.update()
    return util.report(objects=[o.name for o in made], trims=[trim_info(o.name)["trim"] for o in made])


def add_skirting(room=None, house_style=DEFAULT_STYLE, name=None, **params):
    """Put skirting along a room's walls; without room, in every room that has none yet.

    It stops at door openings (and their architraves) and follows them when they change.
    house_style: default 'Skirting'; extra params (see set_style) are this trim's own values,
    e.g. height_cm=9 or profile='Rounded'.
    """
    return _add_many(room, "floor", house_style, None, name, params)


def add_ceiling_trim(room=None, house_style=CEILING_STYLE, ceiling_cm=None, name=None, **params):
    """Put ceiling trim (taklist) along a room's walls; without room, in every room that has
    none yet. ceiling_cm: the room height (default: the height of the walls)."""
    return _add_many(room, "ceiling", house_style, ceiling_cm, name, params)


def set_part(name, ceiling_cm=None, **params):
    """Change one trim: look values are its own (reset_part removes them); ceiling_cm moves
    ceiling trim."""
    o, d = KIND.get(name)
    if ceiling_cm is not None:
        d["ceiling_cm"] = float(ceiling_cm)
        util.set_json(o, P_TRIM, d)
        _rebuild(o)
    if params:
        KIND.set_own(o, d, params)
    bpy.context.view_layer.update()
    return trim_info(o.name)


def reset_part(name):
    """Remove a trim's own look values, so it follows its house style again."""
    return trim_info(KIND.reset(name).name)


def trim_info(name):
    o, d = KIND.get(name)
    mod = KIND.mod(o)
    runs = len(o.data.polygons)
    length = 0.0
    for p in o.data.polygons:
        vs = [o.data.vertices[i].co for i in p.vertices]
        length += max((vs[0] - vs[1]).length, (vs[0] - vs[3]).length if len(vs) > 3 else 0.0)
    info = {"room": d["room"], "where": d["where"], "house_style": d["style"], "own_values": d.get("overrides", {}),
            "values": {p: KIND.from_node(p, mod) for p in STYLE_PARAMS}, "pieces": runs,
            "length_cm": round(length * 100, 1)}
    if d["where"] == "ceiling":
        info["ceiling_cm"] = d.get("ceiling_cm")
    return util.report(object=o.name, trim=info)


info = trim_info


def trims():
    return [trim_info(o.name)["trim"] | {"object": o.name} for o in KIND.objects()]


def check_issues(fix=None):
    issues = []
    for o in KIND.objects():
        d = util.get_json(o, P_TRIM)
        try:
            walls.room_polygon(d["room"])
        except HPError as e:
            issues.append({"object": o.name, "problem": str(e)})
            continue
        if fix:
            _rebuild(o)
    return issues


KIND.module = __import__("sys").modules[__name__]
