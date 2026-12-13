# SPDX-License-Identifier: GPL-3.0-or-later
"""What the person has chosen (a room, a piece of furniture, a picture wall, or the whole house),
so the panel can show its settings, and Focus: frame it and hide what is in the way.

Choosing works the Blender way: click a thing in the 3D view, or a collection in the Outliner.
"""

import bpy
from mathutils import Vector

from . import furniture, groups, util
from . import naming as N
from .util import HPError

P_FOCUS = "hp_focus"
# Collections hidden by Focus besides other rooms: ceilings and roofs (Home Planner's English
# names and the Swedish ones people use). Whole words only: 'Taklister' (ceiling trim) stays.
OVERHEAD_WORDS = ("Ceiling", "Ceilings", "Roof", "Roofs", "Innertak", "Tak")


def _parents():
    out = {}
    for c in bpy.data.collections:
        for k in c.children:
            out.setdefault(k.name, c)
    return out


def _chain(collection, parents=None):
    parents = parents or _parents()
    out = []
    while collection is not None and collection not in out:
        out.append(collection)
        collection = parents.get(collection.name)
    return out


def room_collections():
    """{collection name: room} for every room the house knows. A collection that holds the
    floors of several rooms (all floors in one 'Golv') belongs to none of them."""
    rows = groups.groups()["rooms"]
    count = {}
    for r in rows:
        count[r["collection"]] = count.get(r["collection"], 0) + 1
    return {r["collection"]: r["room"] for r in rows if count[r["collection"]] == 1}


def selector_of(o):
    """The selector (picture wall layouts, wardrobe options) whose options hold o, or None."""
    parents = _parents()
    for c in o.users_collection:
        for x in _chain(c, parents):
            if x.get("hp_selector"):
                return x["hp_selector"]
    return None


def _room_of_collection(c, rooms, parents):
    for x in _chain(c, parents):
        if x.name in rooms:
            return rooms[x.name]
    return None


def target(active=None, selected=True, collection=None):
    """What is chosen: {'kind': 'house' | 'room' | 'furniture' | 'selector' | 'part', 'name': ...}.

    active: the active object; selected: whether it is selected (a deselected active object
    does not count); collection: the Outliner's active collection. A selected object wins over
    the collection. 'part' is a door, a window, a trim or a kitchen: their own panels show.
    """
    rooms = room_collections()
    parents = _parents()
    if active is not None and selected:
        if active.get(N.P_KIND) == "floor" and active.get(N.P_ROOM):
            return {"kind": "room", "name": active[N.P_ROOM]}
        sel = selector_of(active)
        if sel:
            return {"kind": "selector", "name": sel}
        p = furniture.piece(active)
        if p is not None:
            return {"kind": "furniture", "name": p.name, "room": p.get(N.P_ROOM)}
        if active.get(N.P_KIND):
            return {"kind": "part", "name": active.name}
        for c in active.users_collection:
            r = _room_of_collection(c, rooms, parents)
            if r:
                return {"kind": "room", "name": r}
    if collection is not None and collection is not bpy.context.scene.collection:
        if collection.get("hp_selector"):
            return {"kind": "selector", "name": collection["hp_selector"]}
        r = _room_of_collection(collection, rooms, parents)
        if r:
            return {"kind": "room", "name": r}
    return {"kind": "house", "name": None}


def target_from(context):
    ao = context.active_object
    lc = context.view_layer.active_layer_collection
    return target(ao, bool(ao and ao.select_get()), lc.collection if lc else None)


# --- Focus ------------------------------------------------------------------------------------

def _objects_of(kind, name):
    if kind == "room":
        cols = [c for c, r in room_collections().items() if r == name]
        objs = [o for c in cols for o in bpy.data.collections[c].all_objects]
        floors = [o for o in bpy.data.objects if o.get(N.P_KIND) == "floor" and o.get(N.P_ROOM) == name]
        return floors or objs, name
    if kind == "selector":
        root = next((c for c in bpy.data.collections if c.get("hp_selector") == name), None)
        if root is None:
            raise HPError("No selector '%s'" % name)
        objs = [o for o in root.all_objects if o.type == "MESH"]
        sel = bpy.data.objects.get(name)
        room = sel.get(N.P_ROOM) if sel else None
        if room is None:
            r = _room_of_collection(root, room_collections(), _parents())
            room = r
        return objs, room
    o = util.obj(name)
    return [o] + [k for k in o.children_recursive if k.type == "MESH"], o.get(N.P_ROOM)


def _overhead_lcs():
    out = []
    for lc in groups._layer_collections():
        n = lc.collection.name
        first = N.split(n)[0] if N.SEP in n else n
        if first.split(" ")[0].split(".")[0] in OVERHEAD_WORDS:
            out.append(lc)
    return out


def _views():
    wm = bpy.context.window_manager
    for w in (wm.windows if wm else []):
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                yield a


def focus(kind, name=None):
    """Frame a room, a piece of furniture or a picture wall, and hide other rooms, ceilings and
    roofs. kind: 'room', 'furniture' or 'selector'. unfocus() puts everything back."""
    if kind not in ("room", "furniture", "selector"):
        raise HPError("kind is 'room', 'furniture' or 'selector'")
    unfocus()
    objs, room = _objects_of(kind, name)
    if not objs:
        raise HPError("Nothing to show for %s '%s'" % (kind, name))
    hidden = []
    rooms = room_collections()
    overhead = {lc.collection.name for lc in _overhead_lcs()}
    keep = {c for c, r in rooms.items() if r == room}
    for lc in groups._layer_collections():
        n = lc.collection.name
        if (n in rooms and n not in keep) or n in overhead:
            if not lc.hide_viewport:
                lc.hide_viewport = True
                hidden.append(n)
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    centre = (lo + hi) / 2
    size = max((hi - lo).length, 1.0)
    views = []
    for a in _views():
        r3d = a.spaces.active.region_3d
        views.append({"perspective": r3d.view_perspective, "location": list(r3d.view_location),
                      "rotation": list(r3d.view_rotation), "distance": r3d.view_distance})
        if r3d.view_perspective == "CAMERA":
            r3d.view_perspective = "PERSP"
        r3d.view_location = centre
        r3d.view_distance = size * 0.95
        a.tag_redraw()
    util.set_json(bpy.context.scene, P_FOCUS, {"kind": kind, "name": name, "hidden": hidden, "views": views})
    return util.report(focus=kind, name=name, room=room, hidden=hidden)


def focused():
    return util.get_json(bpy.context.scene, P_FOCUS, None)


def unfocus():
    """Back from Focus: what it hid shows again, and the view goes back."""
    f = focused()
    if not f:
        return util.report(unfocused=False)
    lcs = {lc.collection.name: lc for lc in groups._layer_collections()}
    for n in f.get("hidden", []):
        if n in lcs:
            lcs[n].hide_viewport = False
    for a, v in zip(_views(), f.get("views", [])):
        r3d = a.spaces.active.region_3d
        r3d.view_location = v["location"]
        r3d.view_rotation = v["rotation"]
        r3d.view_distance = v["distance"]
        r3d.view_perspective = v["perspective"]
        a.tag_redraw()
    del bpy.context.scene[P_FOCUS]
    return util.report(unfocused=True)


# --- a simpler Outliner ----------------------------------------------------------------------

_OUTLINER_FILTERS = ("use_filter_object_content", "use_filter_object_others", "show_restrict_column_select",
                     "show_restrict_column_render")


def _outliners():
    wm = bpy.context.window_manager
    for w in (wm.windows if wm else []):
        for a in w.screen.areas:
            if a.type == "OUTLINER":
                yield a


def simple_outliner(on=True):
    """The Outliner shows rooms, collections and things only: no modifiers, materials or mesh
    data under each object, and only the eye column. on=False puts the filters back."""
    sc = bpy.context.scene
    n = 0
    for a in _outliners():
        sp = a.spaces.active
        if on:
            sc["hp_outliner_before"] = {f: bool(getattr(sp, f)) for f in _OUTLINER_FILTERS if hasattr(sp, f)}
            for f in _OUTLINER_FILTERS:
                if hasattr(sp, f):
                    setattr(sp, f, False)
        else:
            before = sc.get("hp_outliner_before") or {}
            for f in _OUTLINER_FILTERS:
                if hasattr(sp, f):
                    setattr(sp, f, bool(before.get(f, True)))
        a.tag_redraw()
        n += 1
    sc["hp_simple_outliner"] = bool(on)
    return util.report(outliners=n, simple=bool(on))
