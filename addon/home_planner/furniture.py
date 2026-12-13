# SPDX-License-Identifier: GPL-3.0-or-later
"""Move furniture on the floor (X/Y and turning around Z) with collision checks."""

import math

import bpy
from mathutils import Vector

from . import adopt, doors, geom, kitchens, util, wardrobes, walls
from . import naming as N
from .util import HPError

TOUCH_CM = 0.5   # overlaps smaller than this count as touching, not colliding
FLAT_CM = 2.0    # things lower than this (rugs, mats) lie on the floor: you can stand on them
_in_handler = False


def movable(o):
    return o is not None and bool(o.get(N.P_MOVABLE)) and (o.type == "MESH" or
                                                           (o.type == "EMPTY" and o.get("hp_group_root")))


FIXED_KINDS = {"door", "window", "trim", "cabinet", "worktop", "wardrobe", "sliding_doors", "wall", "floor",
               "picture", "floorplan", "label", "selector", "camera", "photo_part"}
# Collections whose things are furniture even before anyone said so (English groups from the naming
# spec, and the Swedish words people use), and those that are not (pictures hang on walls).
FURNITURE_WORDS = ("Furniture", "Appliances", "Lighting", "Decor", "Plants", "Textiles",
                   "Möbler", "Vitvaror", "Belysning", "Dekor", "Växter", "Textilier")
NOT_FURNITURE_WORDS = ("Pictures", "Tavl")


def _owner(o):
    """The outermost movable piece o is part of (the dining group, not its chair), or None."""
    found = None
    while o is not None:
        if movable(o):
            found = o
        o = o.parent
    return found


def _collection_names(o):
    parents = {}
    for c in bpy.data.collections:
        for k in c.children:
            parents.setdefault(k.name, c)
    out = []
    for c in o.users_collection:
        while c is not None and c.name not in out:
            out.append(c.name)
            c = parents.get(c.name)
    return out


def _top_if_furniture(o):
    top = o
    while top.parent is not None:
        top = top.parent
    if top.type not in ("MESH", "EMPTY") or top.get(N.P_KIND) in FIXED_KINDS:
        return None
    if top.get("hp_obstacle") or top.get("hp_wall_surface"):
        return None
    if top.type == "EMPTY" and not any(k.type == "MESH" for k in top.children_recursive):
        return None
    names = _collection_names(top)
    if any(n.startswith(w) for n in names for w in NOT_FURNITURE_WORDS):
        return None
    if not any(n.startswith(w) for n in names for w in FURNITURE_WORDS):
        return None
    return top


def part_mode():
    wm = bpy.context.window_manager
    return getattr(wm, "hp_move_what", "GROUP") == "PART" if wm else False


def piece(o, part=None):
    """What a click on o moves: the whole piece it belongs to (the dining group for a chair),
    or with part=True (the panel's 'Just this part') the part of it that o is in. A piece is
    movable already, or stands in a furniture collection (Furniture, Möbler, Växter, ...).
    None for walls, doors, kitchens, pictures and everything else."""
    if o is None:
        return None
    owner = _owner(o)
    top = _top_if_furniture(o)
    if owner is None or (top is not None and owner in top.children_recursive):
        whole = top
    else:
        whole = owner
    if whole is None or o is whole or not (part_mode() if part is None else part):
        return whole
    x = o
    while x.parent is not None and x.parent is not whole:
        x = x.parent
    return x if x.parent is whole else whole


def is_group_part(o):
    """True when o is inside a bigger piece, so the panel can offer 'Just this part'."""
    return o is not None and piece(o, part=False) is not piece(o, part=True)



def make_movable(o):
    """Lock o to the floor (moves sideways and turns around the vertical only)."""
    if o.type == "EMPTY":
        o["hp_group_root"] = True
    o.lock_location = (False, False, True)
    o.lock_rotation = (True, True, False)
    o.lock_scale = (True, True, True)
    o[N.P_MOVABLE] = True
    if N.P_KIND not in o:
        o[N.P_KIND] = "product"
    return o


def _local_corners(o):
    """Bounding box corners in the object's own space; for a group empty, of all its meshes."""
    if o.type != "EMPTY":
        return [Vector(c) for c in o.bound_box]
    inv = o.matrix_world.inverted()
    pts = []
    for k in o.children_recursive:
        if k.type == "MESH":
            pts += [inv @ (k.matrix_world @ Vector(c)) for c in k.bound_box]
    if not pts:
        return [Vector((0, 0, 0))] * 8
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    return [Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def footprint(o):
    """Object's oriented footprint (4 corners, metres) and its height range."""
    mw = o.matrix_world
    local = _local_corners(o)
    zs = [(mw @ p).z for p in local]
    xs = [p.x for p in local]
    ys = [p.y for p in local]
    z0 = min(p.z for p in local)
    quad_local = [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]
    quad = [tuple((mw @ Vector((x, y, z0)))[:2]) for x, y in quad_local]
    return quad, min(zs), max(zs)


def parts(o):
    """Footprints to test: one box for a piece, one box per mesh for a group (a dining set is
    a table and chairs, not one big box)."""
    if o.type == "EMPTY":
        ps = [footprint(k) for k in o.children_recursive if k.type == "MESH"]
        return ps or [footprint(o)]
    return [footprint(o)]


def collisions(name=None, touch_cm=TOUCH_CM):
    """List what an object collides with (other furniture and walls).

    Without name, checks every movable object. Overlaps are reported in cm.
    """
    if not _in_handler:
        bpy.context.view_layer.update()
    targets = [util.obj(name)] if name else [o for o in bpy.data.objects if movable(o) and o.visible_get()]
    others = [o for o in bpy.data.objects if movable(o) and o.visible_get()]
    obst = walls.wall_obstacles()
    swings = doors.swing_areas()
    fixed = kitchens.fixtures() + wardrobes.fixtures()
    t = touch_cm * util.CM
    out = []
    seen = set()
    for a in targets:
        if not movable(a):
            raise HPError("'%s' is not movable furniture" % a.name)
        pa = parts(a)
        hits = []
        for b in others:
            if b is a or (b.name, a.name) in seen or b in a.children_recursive or a in b.children_recursive:
                continue
            if a.get("hp_allow_overlap") or b.get("hp_allow_overlap"):
                continue
            depth = 0.0
            for fa, za0, za1 in pa:
                for fb, zb0, zb1 in parts(b):
                    if za1 - za0 < FLAT_CM * util.CM or zb1 - zb0 < FLAT_CM * util.CM:
                        continue
                    if geom.interval_overlap(za0, za1, zb0, zb1) <= t:
                        continue
                    depth = max(depth, geom.convex_overlap_depth(fa, fb))
            if depth > t:
                hits.append({"with": b.name, "kind": "furniture", "overlap_cm": round(depth * 100, 1)})
                if not name:
                    seen.add((a.name, b.name))
        own = {k.name for k in a.children_recursive} | {a.name}
        for fa, za0, za1 in pa:
            for wname in adopt.obstacle_hits(fa, za0, za1, t):
                if wname not in own and not any(h["with"] == wname for h in hits):
                    ob = bpy.data.objects[wname]
                    # how deep, measured on the obstacle's own box: exact for a straight wall or a
                    # stove, about right for an L-shaped piece
                    depth = geom.convex_overlap_depth(fa, footprint(ob)[0])
                    hits.append({"with": wname, "kind": "wall" if ob.get("hp_wall_surface") else "fixed",
                                 "overlap_cm": round(depth * 100, 1) if depth > t else None})
            for quad, z0, z1, wname in obst:
                if geom.interval_overlap(za0, za1, z0, z1) <= t:
                    continue
                depth = geom.convex_overlap_depth(fa, quad)
                if depth > t:
                    h = next((h for h in hits if h["with"] == wname), None)
                    if h is None:
                        hits.append({"with": wname, "kind": "wall", "overlap_cm": round(depth * 100, 1)})
                    else:
                        h["overlap_cm"] = max(h["overlap_cm"] or 0, round(depth * 100, 1))
            for quad, z0, z1, fname in fixed:
                if geom.interval_overlap(za0, za1, z0, z1) <= t:
                    continue
                depth = geom.convex_overlap_depth(fa, quad)
                if depth > t and not any(h["with"] == fname for h in hits):
                    hits.append({"with": fname, "kind": "fixture", "overlap_cm": round(depth * 100, 1)})
            for poly, z0, z1, dname in swings:
                if za1 - za0 < FLAT_CM * util.CM or geom.interval_overlap(za0, za1, z0, z1) <= t:
                    continue
                depth = geom.convex_overlap_depth(fa, poly)
                if depth > t and not any(h["with"] == dname for h in hits):
                    hits.append({"with": dname, "kind": "door swing", "overlap_cm": round(depth * 100, 1)})
        if hits:
            out.append({"object": a.name, "collides_with": hits})
    return out


def move_furniture(name, x_cm=None, y_cm=None, rotation_deg=None, dx_cm=0.0, dy_cm=0.0, turn_deg=0.0,
                   allow_collision=False):
    """Move furniture on the floor. Absolute (x_cm, y_cm, rotation_deg) or relative (dx, dy, turn).

    If the new position collides with a wall or other furniture the move is undone,
    unless allow_collision is True. The answer lists the collisions either way.
    """
    o = util.obj(name)
    if not movable(o):
        raise HPError("'%s' is not movable furniture. Use lock_to_floor first if it should be." % o.name)
    old_loc = o.location.copy()
    old_rot = o.rotation_euler.copy()
    x = o.location.x if x_cm is None else x_cm * util.CM
    y = o.location.y if y_cm is None else y_cm * util.CM
    r = o.rotation_euler.z if rotation_deg is None else math.radians(rotation_deg)
    o.location.x = x + dx_cm * util.CM
    o.location.y = y + dy_cm * util.CM
    o.rotation_euler.z = r + math.radians(turn_deg)
    bpy.context.view_layer.update()
    hits = collisions(o.name)
    moved = True
    if hits and not allow_collision:
        o.location = old_loc
        o.rotation_euler = old_rot
        bpy.context.view_layer.update()
        moved = False
    return util.report(object=o.name, moved=moved, collisions=hits[0]["collides_with"] if hits else [],
                       location_cm=util.to_cm(list(o.location[:2])),
                       rotation_deg=round(math.degrees(o.rotation_euler.z), 1))


def gap_cm(a, b):
    """Shortest floor distance between two objects' footprints in cm (0 = touching/overlap)."""
    bpy.context.view_layer.update()
    fa = footprint(util.obj(a))[0]
    fb = footprint(util.obj(b))[0]
    return round(geom.convex_gap(fa, fb) * 100.0, 1)


# --- live collision feedback in the UI ------------------------------------------------

_live = {"object": None, "matrix": None, "hits": []}


def live_state():
    return _live


@bpy.app.handlers.persistent
def _on_depsgraph(scene, depsgraph):
    a = bpy.context.view_layer.objects.active if bpy.context.view_layer else None
    o = a if movable(a) else _owner(a)
    if o is None:
        if _live["object"] is not None:
            _live.update(object=None, matrix=None, hits=[])
        return
    m = tuple(round(v, 5) for row in o.matrix_world for v in row)
    if _live["object"] == o.name and _live["matrix"] == m:
        return
    global _in_handler
    _in_handler = True
    try:
        hits = collisions(o.name)
    except Exception:
        hits = []
    finally:
        _in_handler = False
    _live.update(object=o.name, matrix=m, hits=hits[0]["collides_with"] if hits else [])


def register():
    if _on_depsgraph not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph)


def unregister():
    if _on_depsgraph in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph)
