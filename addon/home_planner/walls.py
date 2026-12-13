# SPDX-License-Identifier: GPL-3.0-or-later
"""Walls, openings and room floors. All inputs are in centimetres."""

import bmesh
import bpy
from mathutils import Vector

from . import geom, parts, util
from . import naming as N
from .util import HPError

DEFAULT_HEIGHT_CM = 240.0


def _wall_material():
    return util.material("MAT Wall White", util.hex_color("#ecebe6"), 0.85)


def _floor_material():
    return util.material("MAT Floor Oak", util.hex_color("#b89466"), 0.6)


def _definition(o):
    d = util.get_json(o, N.P_WALL)
    if not d:
        raise HPError("'%s' is not a Home Planner wall" % o.name)
    return d


def _build_mesh(name, d):
    pts = [(x * util.CM, y * util.CM) for x, y in d["points_cm"]]
    ops = [{
        "segment": o["segment"],
        "offset": o["offset_cm"] * util.CM,
        "width": o["width_cm"] * util.CM,
        "height": o["height_cm"] * util.CM,
        "sill": o.get("sill_cm", 0.0) * util.CM,
    } for o in d.get("openings", [])]
    pieces = geom.wall_pieces(pts, d["closed"], d["thickness_cm"] * util.CM, d["height_cm"] * util.CM,
                              d.get("align", "center"), ops)
    verts, faces = [], []
    for quad, z0, z1, _seg in pieces:
        b = len(verts)
        for z in (z0, z1):
            for x, y in quad:
                verts.append((x, y, z))
        # quad order: L0, L1, R1, R0 -> bottom 0..3, top 4..7
        faces += [(b + 0, b + 3, b + 2, b + 1), (b + 4, b + 5, b + 6, b + 7),
                  (b + 0, b + 1, b + 5, b + 4), (b + 1, b + 2, b + 6, b + 5),
                  (b + 2, b + 3, b + 7, b + 6), (b + 3, b + 0, b + 4, b + 7)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    me.update()
    # make every face point outwards
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    me.materials.append(_wall_material())
    return me, pieces


def draw_walls(points_cm, thickness_cm=12.0, height_cm=DEFAULT_HEIGHT_CM, closed=False,
               align="center", name="Walls", room=None):
    """Build walls along a polyline.

    points_cm: [[x, y], ...] in cm, x to the right and y up as seen on the floor plan.
    align: 'center' (points are the wall centre line), 'left' or 'right' (points are that
    face of the wall, looking from one point to the next).
    Returns each segment's length on the drawn line and on both faces, so the user can
    measure two walls at home and compare.
    """
    if len(points_cm) < 2:
        raise HPError("draw_walls needs at least two points")
    if thickness_cm <= 0 or height_cm <= 0:
        raise HPError("thickness_cm and height_cm must be positive")
    label = name if not room else N.item_name(name, room)
    oname = util.unique_object_name(label)
    d = {"points_cm": [[float(x), float(y)] for x, y in points_cm], "closed": bool(closed),
         "thickness_cm": float(thickness_cm), "height_cm": float(height_cm), "align": align,
         "openings": []}
    me, pieces = _build_mesh(oname, d)
    o = bpy.data.objects.new(oname, me)
    util.get_collection(N.WALL_PREFIX, util.top(N.HOUSE)).objects.link(o)
    o[N.P_KIND] = "wall"
    util.set_json(o, N.P_WALL, d)
    o.lock_location = o.lock_rotation = o.lock_scale = (True, True, True)
    parts.changed()
    return util.report(object=o.name, segments=_segments_cm(d), pieces=len(pieces))


def _segments_cm(d):
    rep = geom.segment_report(d["points_cm"], d["closed"], d["thickness_cm"], d.get("align", "center"))
    return [{k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items()} for r in rep]


def locate_on_wall(wall, at_cm):
    """Which segment of a wall a point (x, y in cm, plan coordinates) is on, and how far along
    it from the segment's first point. Use it to turn a point read from the floor plan into
    segment and offset_cm, or pass at_cm straight to add_door, add_window or add_opening."""
    o = util.obj(wall)
    d = _definition(o)
    p = (at_cm[0] * util.CM, at_cm[1] * util.CM)
    best = None
    for i, (a, b) in enumerate(geom.wall_segments([(x * util.CM, y * util.CM) for x, y in d["points_cm"]],
                                                    d["closed"])):
        ab = geom.sub(b, a)
        L = geom.length(ab)
        if L < 1e-9:
            continue
        u = geom.mul(ab, 1.0 / L)
        t = max(0.0, min(L, (p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]))
        q = geom.add(a, geom.mul(u, t))
        dist = geom.length(geom.sub(p, q))
        if best is None or dist < best[2]:
            best = (i, t, dist, L)
    if best is None:
        raise HPError("Wall '%s' has no segments" % o.name)
    i, t, dist, L = best
    return util.report(wall=o.name, segment=i, along_cm=round(t * 100, 1), segment_length_cm=round(L * 100, 1),
                       distance_cm=round(dist * 100, 1))


def resolve_position(wall, segment, offset_cm, width_cm, at_cm):
    """segment and offset_cm as given, or from at_cm (the centre of the opening, in cm)."""
    if at_cm is None:
        if segment is None or offset_cm is None:
            raise HPError("Give segment and offset_cm, or at_cm=(x, y) for the centre of the opening")
        return int(segment), float(offset_cm)
    r = locate_on_wall(wall, at_cm)
    d = _definition(util.obj(wall))
    if r["distance_cm"] > d["thickness_cm"] / 2.0 + 30.0:
        raise HPError("The point (%g, %g) is %g cm from wall '%s': is it the right wall?"
                      % (at_cm[0], at_cm[1], r["distance_cm"], r["wall"]))
    return r["segment"], round(r["along_cm"] - width_cm / 2.0, 1)


def add_opening(wall, segment=None, offset_cm=None, width_cm=None, height_cm=None, sill_cm=0.0, kind="door",
                label=None, at_cm=None):
    """Cut a door or window hole (or an open passage) into one segment of a wall.

    offset_cm is measured along the drawn line from the segment's first point to the
    near edge of the opening. Or give at_cm=(x, y), the centre of the opening in plan cm,
    and the segment and offset are found. Doors and passages have sill_cm 0.
    """
    if width_cm is None or height_cm is None:
        raise HPError("add_opening needs width_cm and height_cm")
    segment, offset_cm = resolve_position(wall, segment, offset_cm, width_cm, at_cm)
    o = util.obj(wall)
    d = _definition(o)
    nseg = len(geom.wall_segments(d["points_cm"], d["closed"]))
    if not 0 <= segment < nseg:
        raise HPError("Wall '%s' has segments 0-%d" % (o.name, nseg - 1))
    import uuid
    op = {"id": uuid.uuid4().hex[:8], "segment": int(segment), "offset_cm": float(offset_cm),
          "width_cm": float(width_cm), "height_cm": float(height_cm), "sill_cm": float(sill_cm), "kind": kind,
          "label": label or kind.capitalize()}
    test = dict(d, openings=d["openings"] + [op])
    _apply(o, test)
    return util.report(object=o.name, openings=len(test["openings"]), opening_id=op["id"])


def _apply(o, d):
    """Check a changed wall definition, rebuild the mesh and store it (or raise HPError)."""
    for op in d.get("openings", []):
        if op.get("sill_cm", 0) + op["height_cm"] > d["height_cm"] + 1e-6:
            raise HPError("Opening is taller than the wall (%g + %g > %g cm)"
                          % (op.get("sill_cm", 0), op["height_cm"], d["height_cm"]))
    try:
        new_me, _ = _build_mesh(o.data.name, d)
    except ValueError as e:
        raise HPError("Opening does not fit: %s" % e) from None
    old = o.data
    o.data = new_me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    util.set_json(o, N.P_WALL, d)
    parts.changed()


def find_opening(wall, opening_id):
    o = util.obj(wall)
    d = _definition(o)
    for op in d.get("openings", []):
        if op.get("id") == opening_id:
            return o, d, op
    raise HPError("Wall '%s' has no opening %s" % (wall, opening_id))


def update_opening(wall, opening_id, **changes):
    """Change an opening (offset_cm, width_cm, height_cm, sill_cm) and rebuild the wall."""
    o, d, op = find_opening(wall, opening_id)
    new = dict(d, openings=[dict(x, **changes) if x.get("id") == opening_id else x for x in d["openings"]])
    _apply(o, new)
    return next(x for x in new["openings"] if x.get("id") == opening_id)


def remove_opening(wall, opening_id):
    o, d, _ = find_opening(wall, opening_id)
    _apply(o, dict(d, openings=[x for x in d["openings"] if x.get("id") != opening_id]))
    return util.report(object=o.name, removed=opening_id)


def segment_frame(wall, segment):
    """Start point, direction, left normal (metres) and the wall-centre offset of a segment."""
    o = util.obj(wall)
    d = _definition(o)
    segs = geom.wall_segments([(x * util.CM, y * util.CM) for x, y in d["points_cm"]], d["closed"])
    if not 0 <= segment < len(segs):
        raise HPError("Wall '%s' has segments 0-%d" % (o.name, len(segs) - 1))
    a, b = segs[segment]
    direction = geom.norm(geom.sub(b, a))
    oL, oR = geom.wall_offsets(d["thickness_cm"] * util.CM, d.get("align", "center"))
    return o, d, a, direction, geom.left_normal(direction), (oL + oR) / 2.0


def wall_info(wall):
    o = util.obj(wall)
    d = _definition(o)
    return util.report(object=o.name, definition=d, segments=_segments_cm(d))


def add_room(room, points_cm, floor_material=None):
    """Create a room: its collections and a floor polygon (inside faces of the walls, in cm)."""
    if len(points_cm) < 3:
        raise HPError("A room floor needs at least three points")
    pts = [(x * util.CM, y * util.CM) for x, y in points_cm]
    if geom.polygon_area(pts) < 0:
        pts.reverse()
    name = N.floor_name(room)
    if name in bpy.data.objects:
        raise HPError("Room '%s' already exists" % room)
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x, y, 0.0) for x, y in pts], [], [list(range(len(pts)))])
    me.update()
    me.materials.append(bpy.data.materials.get(floor_material) if floor_material else _floor_material())
    o = bpy.data.objects.new(name, me)
    util.room_collection(room).objects.link(o)
    o[N.P_KIND] = "floor"
    o[N.P_ROOM] = room
    o.lock_location = o.lock_rotation = o.lock_scale = (True, True, True)
    parts.changed()
    area = abs(geom.polygon_area(pts))
    return util.report(object=o.name, room=room, area_m2=round(area, 2),
                       bounds_cm=_bounds_cm(points_cm))


def _bounds_cm(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return {"x": [min(xs), max(xs)], "y": [min(ys), max(ys)],
            "width": round(max(xs) - min(xs), 1), "depth": round(max(ys) - min(ys), 1)}


def rooms():
    out = []
    for o in bpy.data.objects:
        if o.get(N.P_KIND) == "floor":
            pts = [(v.co.x, v.co.y) for v in o.data.vertices]
            out.append({"room": o.get(N.P_ROOM), "floor": o.name,
                        "area_m2": round(abs(geom.polygon_area(pts)), 2)})
    return out


def room_polygon(room):
    o = next((x for x in bpy.data.objects if x.get(N.P_KIND) == "floor" and x.get(N.P_ROOM) == room), None) \
        or bpy.data.objects.get(N.floor_name(room))
    if o is None:
        raise HPError("No room called '%s' (expected an object '%s')" % (room, N.floor_name(room)))
    mw = o.matrix_world
    return [tuple((mw @ v.co)[:2]) for v in o.data.vertices]


def wall_obstacles():
    """Solid wall boxes as (footprint quad in metres, z0, z1, wall name)."""
    out = []
    for o in bpy.data.objects:
        if o.get(N.P_KIND) != "wall" or not o.visible_get():
            continue
        d = util.get_json(o, N.P_WALL)
        if not d:
            continue
        pts = [(x * util.CM, y * util.CM) for x, y in d["points_cm"]]
        ops = [{"segment": p["segment"], "offset": p["offset_cm"] * util.CM, "width": p["width_cm"] * util.CM,
                "height": p["height_cm"] * util.CM, "sill": p.get("sill_cm", 0) * util.CM}
               for p in d.get("openings", [])]
        mw = o.matrix_world
        for quad, z0, z1, _ in geom.wall_pieces(pts, d["closed"], d["thickness_cm"] * util.CM,
                                                d["height_cm"] * util.CM, d.get("align", "center"), ops):
            q = [tuple((mw @ Vector((x, y, 0)))[:2]) for x, y in quad]
            out.append((q, z0 + mw.translation.z, z1 + mw.translation.z, o.name))
    return out
