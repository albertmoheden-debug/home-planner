# SPDX-License-Identifier: GPL-3.0-or-later
"""Small bpy helpers shared by the commands."""

import json

import bpy
from mathutils import Vector

from . import naming as N

CM = 0.01


class HPError(Exception):
    """A command could not do what was asked. The message is meant for the user."""


def cm(v):
    """cm -> metres (scalar or sequence)."""
    if isinstance(v, (int, float)):
        return v * CM
    return [x * CM for x in v]


def to_cm(v, digits=1):
    if isinstance(v, (int, float)):
        return round(v * 100.0, digits)
    return [round(x * 100.0, digits) for x in v]


def scene():
    return bpy.context.scene


def get_collection(name, parent=None):
    """Get or create a collection and make sure it is linked under parent (or the scene)."""
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
    if parent is None:
        root = scene().collection
        if c.name not in root.children and not _is_linked_anywhere(c):
            root.children.link(c)
    else:
        if c.name not in parent.children:
            parent.children.link(c)
    return c


def _is_linked_anywhere(c):
    sc = scene().collection
    if c.name in sc.children:
        return True
    return any(c.name in p.children for p in bpy.data.collections)


def top(name):
    return get_collection(name)


def room_collection(room):
    return get_collection(N.room_collection(room), top(N.ROOMS))


def group_collection(group, room):
    if not room:
        return get_collection(group, top(N.WIP))
    return get_collection(N.group_collection(group, room), room_collection(room))


def move_to_collection(obj, coll):
    for c in list(obj.users_collection):
        if c != coll:
            c.objects.unlink(obj)
    if obj.name not in coll.objects:
        coll.objects.link(obj)


def obj(name):
    o = bpy.data.objects.get(name)
    if o is None:
        raise HPError("No object called '%s'" % name)
    return o


def unique_object_name(name):
    return N.unique(name, set(bpy.data.objects.keys()))


def set_json(idblock, key, value):
    idblock[key] = json.dumps(value, ensure_ascii=False)


def get_json(idblock, key, default=None):
    raw = idblock.get(key)
    if raw is None:
        return default
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return default


def material(name, color=(0.8, 0.8, 0.8), roughness=0.5, alpha=1.0):
    """Get or create a simple Principled material."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    if hasattr(m, "use_nodes") and not m.use_nodes:
        try:
            m.use_nodes = True
        except Exception:
            pass
    bsdf = principled(m)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (*color[:3], 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        if alpha < 1.0:
            bsdf.inputs["Alpha"].default_value = alpha
    m.diffuse_color = (*color[:3], alpha)
    m.roughness = roughness
    return m


def principled(m):
    nt = m.node_tree
    if nt is None:
        return None
    for n in nt.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None) or nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.location = (out.location.x - 300, out.location.y)
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    return b


def hex_color(h):
    h = h.lstrip("#")
    if len(h) != 6:
        raise HPError("Colour must look like '#d8cbb3'")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(_srgb_to_linear(c) for c in srgb)


def _srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def world_bounds(objs, depsgraph=None):
    """Axis aligned world bounds of evaluated mesh vertices (fallback: bound_box)."""
    lo = Vector((1e18, 1e18, 1e18))
    hi = -lo
    found = False
    for o in objs:
        mw = o.matrix_world
        pts = None
        if o.type == "MESH" and o.data and len(o.data.vertices):
            pts = (mw @ v.co for v in o.data.vertices)
        elif o.type in {"MESH", "CURVE", "FONT", "SURFACE"}:
            pts = (mw @ Vector(c) for c in o.bound_box)
        if pts is None:
            continue
        for p in pts:
            found = True
            for i in range(3):
                lo[i] = min(lo[i], p[i])
                hi[i] = max(hi[i], p[i])
    if not found:
        return None
    return lo, hi


def link_box_mesh(name, size, origin="bottom"):
    """Mesh box of size (x, y, z) metres with origin at bottom centre (or centre)."""
    sx, sy, sz = (s / 2.0 for s in size)
    z0, z1 = (0.0, size[2]) if origin == "bottom" else (-sz, sz)
    v = [(x, y, z) for z in (z0, z1) for y in (-sy, sy) for x in (-sx, sx)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.update()
    return me


def report(**kw):
    """Commands return plain dicts so the AI can read them as JSON."""
    out = {"ok": True}
    out.update(kw)
    return plain(out)


def plain(v):
    """Convert Blender values (ID property arrays, vectors) into JSON-friendly Python values."""
    if isinstance(v, dict):
        return {k: plain(x) for k, x in v.items()}
    if isinstance(v, (str, bytes, int, float, bool)) or v is None:
        return v
    if hasattr(v, "to_dict"):
        return plain(v.to_dict())
    try:
        return [plain(x) for x in v]
    except TypeError:
        return str(v)


def tag_redraw():
    wm = bpy.context.window_manager
    if not wm:
        return
    for w in wm.windows:
        for a in w.screen.areas:
            a.tag_redraw()
