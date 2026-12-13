# SPDX-License-Identifier: GPL-3.0-or-later
"""Show and hide groups: rooms and categories (the eye in the Outliner, never 'disable')."""

import bpy

from . import naming as N
from . import util
from .util import HPError


def _layer_collections(lc=None):
    lc = lc or bpy.context.view_layer.layer_collection
    yield lc
    for c in lc.children:
        yield from _layer_collections(c)


def groups():
    """Rooms, group collections ('Furniture · Kitchen') and top-level collections with visibility."""
    rooms, cats, tops = [], {}, []
    for lc in _layer_collections():
        name = lc.collection.name
        parts = N.split(name)
        if name in N.TOP_LEVEL:
            tops.append({"collection": name, "visible": not lc.hide_viewport})
        elif len(parts) == 2 and parts[0] == N.ROOM_PREFIX:
            rooms.append({"room": parts[1], "collection": name, "visible": not lc.hide_viewport})
        elif len(parts) == 2 and parts[0] in N.GROUPS:
            cats.setdefault(parts[0], []).append({"collection": name, "visible": not lc.hide_viewport})
    # adopted houses: a room is the collection holding its floor, whatever it is called
    known = {r["room"] for r in rooms}
    lcs = {lc.collection.name: lc for lc in _layer_collections()}
    for o in bpy.data.objects:
        room = o.get(N.P_ROOM)
        if o.get(N.P_KIND) == "floor" and room and room not in known and o.users_collection:
            # a collection called like the room (Rum / Vardagsrum) holds the room's things;
            # otherwise the floor's own collection
            c = bpy.data.collections[room] if room in lcs else o.users_collection[0]
            if c.name in lcs:
                rooms.append({"room": room, "collection": c.name, "visible": not lcs[c.name].hide_viewport})
                known.add(room)
    return {"top": tops, "rooms": rooms, "categories": cats}


def _lc(name):
    for lc in _layer_collections():
        if lc.collection.name == name:
            return lc
    raise HPError("No collection '%s' in this view layer" % name)


def show(collection, visible=True):
    """Show or hide a collection by name, a room by name ('Kitchen'), or a category across all
    rooms ('Furniture')."""
    hit = []
    if collection in N.GROUPS:
        for lc in _layer_collections():
            p = N.split(lc.collection.name)
            if len(p) == 2 and p[0] == collection:
                lc.hide_viewport = not visible
                hit.append(lc.collection.name)
    else:
        name = collection
        if name not in bpy.data.collections and N.room_collection(name) in bpy.data.collections:
            name = N.room_collection(name)
        lc = _lc(name)
        lc.hide_viewport = not visible
        hit.append(name)
    if not hit:
        raise HPError("Nothing matched '%s'" % collection)
    util.tag_redraw()
    return util.report(collections=hit, visible=visible)
