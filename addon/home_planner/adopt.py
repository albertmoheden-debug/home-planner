# SPDX-License-Identifier: GPL-3.0-or-later
"""Adopt a house that was built by hand: make the commands understand it without renaming,
moving or deleting anything. Only hp_ custom properties (and floor locks on furniture) are
added, and remove_adoption() takes them away again.
"""

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import naming as N
from . import util
from .util import HPError

ADOPTED = "hp_adopted"      # marks what adopt_house tagged, so it can be undone


def _objects(spec, types=("MESH",)):
    """Objects from a list of object or collection names (collections include children)."""
    out = []
    for name in spec or []:
        if name in bpy.data.collections:
            out += [o for o in bpy.data.collections[name].all_objects if o.type in types]
        elif name in bpy.data.objects:
            o = bpy.data.objects[name]
            if o.type in types:
                out.append(o)
        else:
            raise HPError("Nothing called '%s' (object or collection)" % name)
    seen, uniq = set(), []
    for o in out:
        if o.name not in seen:
            seen.add(o.name)
            uniq.append(o)
    return uniq


def _room_from(name, prefixes):
    """'Golv · Vardagsrum' -> 'Vardagsrum'; 'Möbler · Vardagsrum' -> 'Vardagsrum'."""
    parts = N.split(name)
    if len(parts) >= 2 and (not prefixes or parts[0] in prefixes):
        return parts[-1] if not parts[-1].isdigit() else parts[-2]
    return None


def _existing_rooms():
    from . import walls
    return walls.rooms()


def _room_of(o, known):
    """The room of a piece from its collections: the nearest collection, going up the tree,
    whose name ends in a known room ('Möbler · Vardagsrum'), or that is a room ('Vardagsrum').
    'Denon Home · ljud' is not a room, so the search goes on to its parent."""
    parents = {}
    for c in bpy.data.collections:
        for k in c.children:
            parents.setdefault(k.name, c)
    for c in o.users_collection:
        while c is not None:
            r = _room_from(c.name, None)
            if r in known:
                return r
            if c.name in known:
                return c.name
            c = parents.get(c.name)
    return None


def _origin_flag(o):
    """Warn when an object's origin lies outside its own footprint (moves by position then mislead)."""
    from . import furniture, geom
    was = o.get(N.P_MOVABLE)
    if o.type == "EMPTY":
        o["hp_group_root"] = True
    quad = furniture.footprint(o)[0]
    if o.type == "EMPTY" and not was:
        del o["hp_group_root"]
    p = tuple(o.matrix_world.translation[:2])
    if geom.point_in_polygon(p, quad) or geom.convex_gap([p, p, p], quad) < 0.05:
        return None
    c = (sum(q[0] for q in quad) / 4, sum(q[1] for q in quad) / 4)
    return ("origin is %.0f cm from the object; move it with dx_cm/dy_cm, or set the origin to the bottom "
            "centre in Blender (Set Origin) first" % (geom.length(geom.sub(p, c)) * 100))


def adopt_house(floors=(), walls=(), furniture=(), fixed=(), floor_prefixes=("Golv", "Floor"), apply=False):
    """Teach Home Planner an existing, hand-built house. Dry run unless apply=True.

    floors: floor objects or collections; each becomes a room, named from '<prefix> · <Room>'.
    walls: wall objects or collections; they become obstacles for collision checks (doors
    and windows count as holes, because the real mesh is used).
    furniture: objects or collections; top-level pieces become movable furniture locked to
    the floor, with their room taken from a collection called '<Group> · <Room>'.
    fixed: fixed things that furniture must not stand in but that are not walls (a hand-built
    kitchen, a stove, a shower): obstacles that are not painted with the walls.
    Nothing is renamed, moved or deleted. Run hp.backup() first when applying.
    """
    plan = {"rooms": [], "walls": 0, "furniture": [], "skipped": []}
    for o in _objects(floors):
        room = _room_from(o.name, floor_prefixes)
        if not room:
            plan["skipped"].append({"object": o.name, "why": "floor name is not '<Golv/Floor> · <Room>'"})
            continue
        plan["rooms"].append({"room": room, "floor": o.name})
    known = {r["room"] for r in plan["rooms"]} | {r["room"] for r in _existing_rooms()}
    wall_objs = _objects(walls)
    fixed_objs = [o for o in _objects(fixed) if o not in wall_objs]
    plan["walls"] = len(wall_objs)
    plan["fixed"] = len(fixed_objs)
    for o in _objects(furniture, types=("MESH", "EMPTY")):
        if o.parent is not None and o.parent.type in {"MESH", "EMPTY"}:
            continue            # parts move with their parent
        if o.type == "EMPTY" and not any(k.type == "MESH" for k in o.children_recursive):
            continue
        room = o.get(N.P_ROOM) or o.get("Rum") or _room_of(o, known)
        plan["furniture"].append({"object": o.name, "room": room, "flag": _origin_flag(o)})
    if not apply:
        return util.report(dry_run=True, **plan, note="Nothing changed. Run again with apply=True.")
    for r in plan["rooms"]:
        o = bpy.data.objects[r["floor"]]
        o[N.P_KIND] = "floor"
        o[N.P_ROOM] = r["room"]
        o[ADOPTED] = True
    for o in wall_objs + fixed_objs:
        o["hp_obstacle"] = True
        o[ADOPTED] = True
    for o in wall_objs:
        o["hp_wall_surface"] = True       # painted per room by set_room_surface
    for f in plan["furniture"]:
        o = bpy.data.objects[f["object"]]
        if o.type == "EMPTY":
            o["hp_group_root"] = True
        o[N.P_MOVABLE] = True
        if N.P_KIND not in o:
            o[N.P_KIND] = "product"
        if f["room"] and N.P_ROOM not in o:
            o[N.P_ROOM] = f["room"]
        o["hp_locks_before"] = [list(o.lock_location), list(o.lock_rotation), list(o.lock_scale)]
        o.lock_location = (False, False, True)
        o.lock_rotation = (True, True, False)
        o.lock_scale = (True, True, True)
        o[ADOPTED] = True
    return util.report(dry_run=False, **plan)


def remove_adoption():
    """Undo adopt_house: remove the tags it added and restore the old locks."""
    n = 0
    for o in bpy.data.objects:
        if not o.get(ADOPTED):
            continue
        locks = o.get("hp_locks_before")
        if locks:
            o.lock_location, o.lock_rotation, o.lock_scale = [tuple(bool(x) for x in l) for l in locks]
        for k in (N.P_KIND, N.P_ROOM, N.P_MOVABLE, "hp_obstacle", "hp_wall_surface", "hp_group_root", "hp_locks_before", ADOPTED):
            if k in o:
                del o[k]
        n += 1
    return util.report(untagged=n)


# --- collisions against hand-built obstacles -----------------------------------------------

_bvh_cache = {}


def _obstacle_bvh(o, dg):
    key = (o.name, tuple(round(v, 6) for row in o.matrix_world for v in row), o.data.name if o.data else "")
    hit = _bvh_cache.get(o.name)
    if hit and hit[0] == key:
        return hit[1]
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    mw = o.matrix_world
    verts = [mw @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    tree = BVHTree.FromPolygons(verts, polys) if polys else None
    _bvh_cache[o.name] = (key, tree)
    return tree


def box_tree(quad, z0, z1, shrink):
    """BVH of the furniture's footprint box, shrunk a little so touching is not a collision."""
    cx = sum(p[0] for p in quad) / 4.0
    cy = sum(p[1] for p in quad) / 4.0
    q = []
    for x, y in quad:
        dx, dy = x - cx, y - cy
        L = (dx * dx + dy * dy) ** 0.5 or 1.0
        q.append((x - dx / L * shrink, y - dy / L * shrink))
    z0, z1 = z0 + shrink, z1 - shrink
    v = [Vector((x, y, z)) for z in (z0, z1) for x, y in q]
    f = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    return BVHTree.FromPolygons(v, f), v


def obstacle_hits(quad, z0, z1, shrink):
    """Names of hand-built obstacles (hp_obstacle) that the furniture box intersects."""
    obs = [o for o in bpy.data.objects if o.get("hp_obstacle") and o.type == "MESH" and o.visible_get()]
    if not obs:
        return []
    dg = bpy.context.evaluated_depsgraph_get()
    tree, verts = box_tree(quad, z0, z1, shrink)
    lo = [min(v[i] for v in verts) for i in range(3)]
    hi = [max(v[i] for v in verts) for i in range(3)]
    out = []
    for o in obs:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        if any(max(p[i] for p in bb) < lo[i] or min(p[i] for p in bb) > hi[i] for i in range(3)):
            continue
        t = _obstacle_bvh(o, dg)
        if t is not None and tree.overlap(t):
            out.append(o.name)
    return out
