# SPDX-License-Identifier: GPL-3.0-or-later
"""Model a piece of furniture from a photo, when there is no maker's model and a size box is
not enough.

The AI looks at the photo and builds the piece from simple parts in a draft:

    hp.start_photo_model("Cat tree", photo_path=..., size_cm=(70, 60, 166))
    oak = hp.photo_material("Cat tree oak", "wood", hex="#b08a5a")
    hp.part_board("Cat tree", "Base", 70, 60, 2.5, (0, 0, 0), oak, corner_radius_cm=5)
    hp.part_post("Cat tree", "Trunk", (0, 0, 2.5), (0, 0, 160), 9, oak)
    hp.compare_with_photo("Cat tree", r"...\\renders\\cat tree check.png")
    hp.finish_photo_model("Cat tree", room="Living Room", location_cm=(320, 140))

Coordinates are cm in the piece's own frame: X is the width (centred on 0), Y the depth
(the front faces -Y) and Z the height from the floor (0). at_cm is the centre of a part's
bottom. The finished piece is scaled exactly to the measured size and becomes a normal
product: it moves, turns and collides like the others.
"""

import math
import os

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

from . import products, util
from . import naming as N
from .util import HPError

P_PHOTO_MODEL = "hp_photo_model"     # on the draft collection and the finished product (JSON)
P_PHOTO_MATERIAL = "hp_photo_material"
KINDS = ("wood", "fabric", "leather", "metal", "plain")
STATUS = "model from photo"


# --- the draft --------------------------------------------------------------------------

def _draft_name(model):
    return N.join(N.PHOTO_MODEL_PREFIX, model)


def _draft(model):
    c = bpy.data.collections.get(_draft_name(model))
    if c is None or c.get(P_PHOTO_MODEL) is None:
        raise HPError("No photo model '%s' is started: call start_photo_model first" % model)
    return c


def _parts(model):
    return [o for o in _draft(model).objects if o.get(N.P_KIND) == "photo_part"]


def start_photo_model(name, photo_path=None, size_cm=None, restart=False, note=""):
    """Start a draft for a piece modelled from a photo.

    name: what the person calls it, e.g. 'Cat tree'.
    photo_path: the photo on this computer (kept private, never in the repository).
    size_cm: (width, depth, height) measured at home, or from size_from_photo. 0 = unknown.
    restart=True throws away the parts of an earlier draft with this name.
    """
    c = bpy.data.collections.get(_draft_name(name))
    if c is not None and c.get(P_PHOTO_MODEL) is not None:
        if not restart:
            raise HPError("A photo model '%s' is already started: add parts to it, or pass restart=True" % name)
        for o in list(c.objects):
            _remove_object(o)
    if photo_path and not os.path.isfile(photo_path):
        raise HPError("No photo at '%s'" % photo_path)
    if size_cm is not None and len(size_cm) != 3:
        raise HPError("size_cm must be (width, depth, height)")
    c = util.get_collection(_draft_name(name), util.top(N.WIP))
    info = {"name": name, "photo": os.path.abspath(photo_path) if photo_path else None,
            "size_cm": [float(s or 0) for s in size_cm] if size_cm else None, "note": note}
    util.set_json(c, P_PHOTO_MODEL, info)
    return util.report(draft=c.name, **info)


def _remove_object(o):
    data = o.data
    bpy.data.objects.remove(o, do_unlink=True)
    if isinstance(data, bpy.types.Mesh) and data.users == 0:
        bpy.data.meshes.remove(data)


def _new_part(model, name, bm, material, at_cm, rotation_deg, smooth=False):
    c = _draft(model)
    oname = N.join(model, name)
    if oname in {o.name for o in c.objects}:
        old = bpy.data.objects[oname]
        _remove_object(old)
    me = bpy.data.meshes.new(oname)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    if isinstance(material, dict):   # the answer from photo_material
        material = material.get("material")
    if material:
        m = bpy.data.materials.get(material)
        if m is None:
            raise HPError("No material '%s': make it with photo_material first" % material)
        me.materials.append(m)
    if rotation_deg and at_cm is not None:
        # turn the shape itself, then put the centre of its (turned) bottom back on the origin,
        # so at_cm stays the centre of the bottom also for a board stood on its edge
        r = rotation_deg if hasattr(rotation_deg, "__len__") else (0, 0, rotation_deg)
        me.transform(Euler([math.radians(a) for a in r]).to_matrix().to_4x4())
        products._centre_bottom(me)
    o = bpy.data.objects.new(oname, me)
    c.objects.link(o)
    o[N.P_KIND] = "photo_part"
    o.location = util.cm(list(at_cm)) if at_cm else (0, 0, 0)
    if material:
        o.color = me.materials[0].diffuse_color
    return o


def _part_report(o):
    bpy.context.view_layer.update()
    lo, hi = util.world_bounds([o])
    return util.report(part=o.name, size_cm=util.to_cm(list(hi - lo)),
                       bottom_cm=round(lo.z * 100, 1), top_cm=round(hi.z * 100, 1))


def _bevel(o, bevel_cm, segments=3):
    if bevel_cm and bevel_cm > 0:
        b = o.modifiers.new("Rounded edges", "BEVEL")
        b.width = bevel_cm * util.CM
        b.segments = segments
        b.limit_method = "ANGLE"
        b.harden_normals = False
        o.modifiers.new("Normals", "WEIGHTED_NORMAL")


# --- parts --------------------------------------------------------------------------------

def part_box(model, name, size_cm, at_cm=(0, 0, 0), material=None, bevel_cm=0.2, rotation_deg=0):
    """A box (w, d, h) in cm, for frames, plinths, drawers and blocky parts.
    at_cm is the centre of its bottom. bevel_cm rounds the edges a little (0 = sharp).
    rotation_deg: a turn around Z, or (x, y, z) degrees."""
    w, d, h = [max(float(v), 0.05) * util.CM for v in size_cm]
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, h / 2), verts=bm.verts)
    o = _new_part(model, name, bm, material, at_cm, rotation_deg)
    _bevel(o, min(bevel_cm, min(w, d, h) * 100 / 2.2))
    return _part_report(o)


def _outline(width, depth, radius, shape, n=12):
    if shape == "oval":
        return [(width / 2 * math.cos(t), depth / 2 * math.sin(t))
                for t in (i * 2 * math.pi / (4 * n * 2) for i in range(4 * n * 2))]
    r = max(0.0, min(radius, width / 2, depth / 2))
    if r <= 1e-6:
        return [(width / 2, depth / 2), (-width / 2, depth / 2), (-width / 2, -depth / 2), (width / 2, -depth / 2)]
    pts = []
    for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        cx, cy = sx * (width / 2 - r), sy * (depth / 2 - r)
        for i in range(n + 1):
            a = (q + i / n) * math.pi / 2
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _prism(outline, h):
    bm = bmesh.new()
    bottom = [bm.verts.new((x, y, 0)) for x, y in outline]
    top = [bm.verts.new((x, y, h)) for x, y in outline]
    n = len(outline)
    bm.faces.new(list(reversed(bottom)))
    bm.faces.new(top)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bottom[i], bottom[j], top[j], top[i]))
    return bm


def part_board(model, name, width_cm, depth_cm, thickness_cm, at_cm=(0, 0, 0), material=None,
               corner_radius_cm=0, shape="rect", bevel_cm=0.3, rotation_deg=0):
    """A flat board: a shelf, a table top, a seat, a platform.
    shape: 'rect' (corner_radius_cm rounds the corners) or 'oval' (also round: equal width and depth).
    Stand it on its edge with rotation_deg=(90, 0, 0) for a door, a drawer front or a back: the
    depth then becomes the height, and at_cm is still the centre of the bottom."""
    if shape not in ("rect", "oval"):
        raise HPError("shape is 'rect' or 'oval'")
    c = util.CM
    bm = _prism(_outline(width_cm * c, depth_cm * c, corner_radius_cm * c, shape), max(thickness_cm, 0.05) * c)
    o = _new_part(model, name, bm, material, at_cm, rotation_deg)
    _bevel(o, min(bevel_cm, thickness_cm / 2.2))
    return _part_report(o)


def part_cushion(model, name, size_cm, at_cm=(0, 0, 0), material=None, softness=0.5, rotation_deg=0):
    """A soft, rounded block: seat and back cushions, a pouf, a mattress, a pillow.
    softness 0..1: how round the edges are (1 = as round as the thinnest side allows)."""
    w, d, h = [max(float(v), 0.5) for v in size_cm]
    r = max(0.05, min(1.0, softness)) * min(w, d, h) / 2 * 0.98
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w * util.CM, d * util.CM, h * util.CM), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, h * util.CM / 2), verts=bm.verts)
    o = _new_part(model, name, bm, material, at_cm, rotation_deg, smooth=True)
    b = o.modifiers.new("Soft edges", "BEVEL")
    b.width = r * util.CM
    b.segments = 6
    b.profile = 0.6
    return _part_report(o)


def _ring(center, u, v, radius, sides, square):
    pts = []
    for k in range(sides):
        a = k * 2 * math.pi / sides + (math.pi / 4 if square else 0)
        rr = radius * (math.sqrt(2) if square else 1)
        pts.append(center + (u * math.cos(a) + v * math.sin(a)) * rr)
    return pts


def _frame(t):
    t = t.normalized()
    up = Vector((0, 0, 1)) if abs(t.z) < 0.99 else Vector((1, 0, 0))
    u = up.cross(t).normalized()
    return u, t.cross(u)


def _sweep(rings, caps=True):
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if caps:
        bm.faces.new(list(reversed(vs[0])))
        bm.faces.new(vs[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def part_post(model, name, from_cm, to_cm, width_cm, material=None, width_to_cm=None, square=False,
              sides=24, bevel_cm=0.0):
    """A straight post between two points: a leg, a pole, a rod, a trunk.
    width_cm is the diameter (or the side, with square=True); width_to_cm tapers it towards to_cm.
    The points are absolute cm in the piece's frame (not relative to at_cm)."""
    a, b = Vector(util.cm(list(from_cm))), Vector(util.cm(list(to_cm)))
    if (b - a).length < 1e-4:
        raise HPError("from_cm and to_cm are the same point")
    u, v = _frame(b - a)
    r0 = width_cm * util.CM / 2
    r1 = (width_to_cm if width_to_cm is not None else width_cm) * util.CM / 2
    sides = 4 if square else max(6, int(sides))
    bm = _sweep([_ring(a, u, v, r0, sides, square), _ring(b, u, v, r1, sides, square)])
    o = _new_part(model, name, bm, material, None, 0, smooth=not square)
    if square:
        _bevel(o, bevel_cm or 0.15)
    return _part_report(o)


def _catmull(points, steps=12):
    p = [Vector(x) for x in points]
    if len(p) < 3:
        return p
    out = []
    for i in range(len(p) - 1):
        p0, p1, p2, p3 = p[max(0, i - 1)], p[i], p[i + 1], p[min(len(p) - 1, i + 2)]
        for s in range(steps):
            t = s / steps
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(p[-1])
    return out


def part_tube(model, name, points_cm, width_cm, material=None, smooth=True, sides=16, width_to_cm=None):
    """A bent tube or branch through points (absolute cm): a chair frame, a lamp arm, a handle,
    a branch. smooth=True rounds the bends; False keeps straight pieces with sharp corners.
    width_to_cm tapers it towards the last point."""
    if len(points_cm) < 2:
        raise HPError("A tube needs at least two points")
    pts = [Vector(util.cm(list(p))) for p in points_cm]
    path = _catmull(pts) if smooth else pts
    r0 = width_cm * util.CM / 2
    r1 = (width_to_cm if width_to_cm is not None else width_cm) * util.CM / 2
    total = sum((b - a).length for a, b in zip(path, path[1:])) or 1.0
    rings, run = [], 0.0
    u_prev = None
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)])
        if t.length < 1e-9:
            t = Vector((0, 0, 1))
        if u_prev is None:
            u, v = _frame(t)
        else:   # carry the frame along, so the tube does not twist
            u = (u_prev - t.normalized() * u_prev.dot(t.normalized())).normalized()
            v = t.normalized().cross(u)
        u_prev = u
        if i:
            run += (p - path[i - 1]).length
        rings.append(_ring(p, u, v, r0 + (r1 - r0) * run / total, max(6, int(sides)), False))
    o = _new_part(model, name, _sweep(rings), material, None, 0, smooth=True)
    return _part_report(o)


def part_lathe(model, name, profile_cm, at_cm=(0, 0, 0), material=None, sides=48):
    """A turned, round part from a profile [(radius_cm, height_cm), ...] read from the bottom up:
    a vase, a lamp base, a pot, a turned leg, a stool seat. A radius of 0 closes the shape there.
    For a hollow part, go up the outside and back down the inside."""
    if len(profile_cm) < 2:
        raise HPError("A profile needs at least two (radius, height) points")
    sides = max(8, int(sides))
    bm = bmesh.new()
    rings = []
    for r, z in profile_cm:
        if r <= 1e-6:
            rings.append([bm.verts.new((0, 0, z * util.CM))])
        else:
            rings.append([bm.verts.new((r * util.CM * math.cos(a), r * util.CM * math.sin(a), z * util.CM))
                          for a in (k * 2 * math.pi / sides for k in range(sides))])
    for a, b in zip(rings, rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        for i in range(sides):
            j = (i + 1) % sides
            if len(a) == 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[i], a[j], b[0]))
            else:
                bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = _new_part(model, name, bm, material, at_cm, 0, smooth=True)
    return _part_report(o)


def part_bowl(model, name, diameter_cm, height_cm, at_cm=(0, 0, 0), material=None, wall_cm=0.8,
              foot_diameter_cm=None, shape="bowl"):
    """A hollow round part: 'bowl' (rounded), 'pot' (straight, tapering to the foot) or
    'shade' (a lamp shade: open at both ends). foot_diameter_cm is the bottom (default: half)."""
    if shape not in ("bowl", "pot", "shade"):
        raise HPError("shape is 'bowl', 'pot' or 'shade'")
    R = diameter_cm / 2
    f = (foot_diameter_cm if foot_diameter_cm is not None else diameter_cm * 0.5) / 2
    wt = max(0.2, min(wall_cm, R / 3))
    n = 12
    outer = []
    for i in range(n + 1):
        t = i / n
        if shape == "bowl":
            r = f + (R - f) * math.sin(t * math.pi / 2)
        else:
            r = f + (R - f) * t
        outer.append((r, height_cm * t))
    inner = [(max(r - wt, 0.05), z) for r, z in reversed(outer)]
    if shape == "shade":
        prof = outer + [(outer[-1][0] - wt, height_cm)] + inner[1:]
        prof = prof + [prof[0]]
    else:
        inner[-1] = (inner[-1][0], min(wt, height_cm / 3))
        prof = [(0, 0)] + outer + inner + [(0, min(wt, height_cm / 3))]
    return part_lathe(model, name, prof, at_cm, material)


def remove_part(model, name):
    """Remove one part from a photo model draft."""
    o = bpy.data.objects.get(N.join(model, name))
    if o is None or o not in _parts(model):
        raise HPError("No part '%s' in photo model '%s'" % (name, model))
    _remove_object(o)
    return util.report(removed=N.join(model, name))


def photo_model_info(model):
    """The draft's parts with their sizes, and the whole size against the measured size."""
    parts = _parts(model)
    bpy.context.view_layer.update()
    info = util.get_json(_draft(model), P_PHOTO_MODEL, {})
    rows = []
    for o in parts:
        lo, hi = util.world_bounds([o]) or (Vector(), Vector())
        rows.append({"part": o.name, "size_cm": util.to_cm(list(hi - lo)),
                     "material": o.data.materials[0].name if o.data.materials else None})
    out = {"model": model, "parts": rows, "photo": info.get("photo"), "size_cm": info.get("size_cm")}
    if parts:
        out["current_size_cm"] = _size_cm(parts)
    return util.report(**out)


# --- materials ----------------------------------------------------------------------------

def photo_material(label, kind="plain", hex=None, rgb=None, roughness=None, grain_axis="x",  # noqa: A002
                   pattern_cm=None, source="photo"):
    """A material 'MAT <label>' that looks like the photo, with a colour picked from the photo.

    kind: 'wood' (grain along grain_axis), 'fabric' (fine weave), 'leather', 'metal' or 'plain'.
    hex ('#b08a5a') or rgb ((176, 138, 90)) is the colour. pattern_cm sets the size of the grain
    or weave (defaults: wood 2 cm, fabric 0.4 cm, leather 1 cm). A colour picked from a photo
    is approximate: the answer says so."""
    if kind not in KINDS:
        raise HPError("kind is one of %s" % ", ".join(KINDS))
    if (hex is None) == (rgb is None):
        raise HPError("Give exactly one of hex or rgb")
    if rgb is not None:
        hex = "#%02x%02x%02x" % tuple(int(x) for x in rgb)  # noqa: A001
    color = util.hex_color(hex)
    rough = roughness if roughness is not None else {"wood": 0.5, "fabric": 0.85, "leather": 0.45,
                                                    "metal": 0.3, "plain": 0.6}[kind]
    name = N.material_name(label)
    m = bpy.data.materials.get(name) or util.material(name, color, rough)
    nt = m.node_tree
    bsdf = util.principled(m)
    for n in list(nt.nodes):
        if n not in (bsdf,) and n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = 1.0 if kind == "metal" else 0.0
    m.diffuse_color = (*color, 1.0)
    m.roughness = rough
    m.metallic = 1.0 if kind == "metal" else 0.0
    if kind in ("wood", "fabric", "leather"):
        size = (pattern_cm or {"wood": 2.0, "fabric": 0.4, "leather": 1.0}[kind]) * util.CM
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        bump = nt.nodes.new("ShaderNodeBump")
        f = 1.0 / size
        if kind == "wood":   # long streaks along the grain: little change along the axis
            axis = "xyz".index(grain_axis) if grain_axis in ("x", "y", "z") else 0
            sc = [f, f, f]
            sc[axis] = f / 18.0
        else:
            sc = [f, f, f]
        mp.inputs["Scale"].default_value = sc
        noise.inputs["Scale"].default_value = 1.0
        noise.inputs["Detail"].default_value = 3.0 if kind != "fabric" else 6.0
        dark, light = (0.74, 1.13) if kind == "wood" else ((0.85, 1.08) if kind == "fabric" else (0.88, 1.06))
        ramp.color_ramp.elements[0].color = (*(min(1.0, c * dark) for c in color), 1.0)
        ramp.color_ramp.elements[1].color = (*(min(1.0, c * light) for c in color), 1.0)
        bump.inputs["Strength"].default_value = {"wood": 0.12, "fabric": 0.28, "leather": 0.2}[kind]
        bump.inputs["Distance"].default_value = 0.00065
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        for i, n in enumerate((tc, mp, noise, ramp, bump)):
            n.location = (-1300 + i * 220, -200)
    info = {"kind": kind, "hex": hex, "approximate": True, "source": source}
    util.set_json(m, P_PHOTO_MATERIAL, info)
    return util.report(material=m.name, **info)


# --- size ---------------------------------------------------------------------------------

def _size_cm(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    lo, hi = _eval_bounds(objs, dg)
    return util.to_cm(list(hi - lo))


def _eval_bounds(objs, dg):
    lo = Vector((1e18, 1e18, 1e18))
    hi = -lo
    for o in objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        try:
            for v in me.vertices:
                p = ev.matrix_world @ v.co
                for i in range(3):
                    lo[i] = min(lo[i], p[i])
                    hi[i] = max(hi[i], p[i])
        finally:
            ev.to_mesh_clear()
    return lo, hi


def fit_group_to_size(model, size_cm=None):
    """Scale the draft's parts so the whole piece is exactly size_cm (w, d, h); 0 keeps that side.
    Defaults to the size given to start_photo_model. Scales around the centre of the bottom.
    A big change (over 15 %) means the parts were far from the photo's proportions: check them."""
    parts = _parts(model)
    if not parts:
        raise HPError("Photo model '%s' has no parts yet" % model)
    size_cm = size_cm or util.get_json(_draft(model), P_PHOTO_MODEL, {}).get("size_cm")
    if not size_cm or not any(size_cm):
        raise HPError("Give size_cm (width, depth, height)")
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    lo, hi = _eval_bounds(parts, dg)
    before = util.to_cm(list(hi - lo))
    fac = [(s * util.CM) / (h - l) if s and (h - l) > 1e-6 else 1.0 for s, l, h in zip(size_cm, lo, hi)]
    pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    S = Matrix.Translation(pivot) @ Matrix.Diagonal((*fac, 1.0)) @ Matrix.Translation(-pivot)
    for o in parts:
        mw = o.matrix_world.copy()
        o.data.transform(mw.inverted() @ S @ mw)
        o.data.update()
    after = _size_cm(parts)
    warn = [("%s changed by %+.0f %%" % (n, (f - 1) * 100)) for n, f in zip(("width", "depth", "height"), fac)
            if abs(f - 1) > 0.15]
    return util.report(before_cm=before, after_cm=after, factors=[round(f, 3) for f in fac],
                       warnings=warn + (["check the parts against the photo"] if warn else []))


def size_from_photo(ruler_px, ruler_cm, measure_px):
    """Sizes from a photo with a folding rule (or an A4 sheet: 29.7 x 21 cm) in it, when the
    person has not measured. ruler_px: the two ends of the known length in the photo.
    measure_px: {'width': [[x, y], [x, y]], 'height': [...], ...}. Only right for lengths in the
    same plane and distance as the ruler: hold it against the front of the piece."""
    def d(a, b):
        return math.hypot(b[0] - a[0], b[1] - a[1])
    k = float(ruler_cm) / max(d(*ruler_px), 1e-6)
    out = {key: round(d(*pts) * k, 1) for key, pts in measure_px.items()}
    return util.report(cm=out, cm_per_px=round(k, 4),
                       note="Approximate: only right in the plane of the ruler. Ask for a tape measure for anything "
                            "that has to fit.")


# --- finish and check ---------------------------------------------------------------------

def finish_photo_model(model, room=None, location_cm=(0.0, 0.0), rotation_deg=0.0, size_cm=None,
                       group=N.DEFAULT_GROUP, source_url="", z_cm=0.0, keep_draft=False):
    """Turn the draft into one product: the parts are joined, scaled exactly to the measured size
    (size_cm, or the one given to start_photo_model) and put in the room. It then moves, turns and
    collides like any product. keep_draft=True keeps the parts (hidden) to change and finish again."""
    c = _draft(model)
    parts = _parts(model)
    if not parts:
        raise HPError("Photo model '%s' has no parts yet" % model)
    info = util.get_json(c, P_PHOTO_MODEL, {})
    size_cm = list(size_cm or info.get("size_cm") or [0, 0, 0])
    oname = util.unique_object_name(N.item_name(model, room))
    merged = products.merge_parts(parts, oname)
    me = merged.data
    bpy.data.objects.remove(merged)
    raw = products._centre_bottom(me)
    raw_cm = [x * 100 for x in raw]
    fac = [(s / r) if s and r > 1e-6 else 1.0 for s, r in zip(size_cm, raw_cm)]
    me.transform(Matrix.Diagonal((*fac, 1.0)))
    products._centre_bottom(me)
    final = [round(x, 1) for x in products._mesh_size_cm(me)]
    flags = ["modelled from a photo: shape approximate, size %s" % ("as measured" if any(size_cm) else "not measured")]
    big = [n for n, f in zip(("width", "depth", "height"), fac) if abs(f - 1) > 0.15]
    if big:
        flags.append("scaled more than 15 %% in %s: check the proportions against the photo" % ", ".join(big))
    o = bpy.data.objects.new(oname, me)
    o[N.P_MODEL_SIZE] = final
    o[N.P_DEVIATION] = [0.0, 0.0, 0.0]
    util.set_json(o, P_PHOTO_MODEL, {**info, "parts": len(parts), "scale": [round(f, 3) for f in fac]})
    if info.get("photo"):
        o[N.P_MODEL] = info["photo"]
    products.put_product(o, size_cm if any(size_cm) else final, STATUS, flags, room, group, location_cm,
                         rotation_deg, z_cm, source_url)
    if keep_draft:
        for p in parts:
            p.hide_set(True)
            p.hide_render = True
    else:
        for p in parts:
            _remove_object(p)
        bpy.data.collections.remove(c)
    return util.report(object=o.name, status=STATUS, size_cm=final, flags=flags, parts=len(parts),
                       draft_kept=bool(keep_draft))


VIEWS = {"front": (0.0, 8.0), "three_quarter": (-35.0, 15.0), "three_quarter_right": (35.0, 15.0),
         "side": (-90.0, 8.0), "side_right": (90.0, 8.0), "top": (0.0, 85.0)}


def compare_with_photo(model, out_path, photo_path=None, view="three_quarter", resolution_px=900):
    """Render the piece next to its photo, to check the shape and colours with the person.

    model: a photo model draft, or a finished product's object name.
    view: 'front', 'three_quarter' (from the front left), 'three_quarter_right', 'side' (from the
    left), 'side_right' or 'top': roughly where the photo was taken from.
    Nothing in the file changes."""
    import numpy as np
    if view not in VIEWS:
        raise HPError("view is one of %s" % ", ".join(VIEWS))
    draft = bpy.data.collections.get(_draft_name(model))
    if draft is not None and draft.get(P_PHOTO_MODEL) is not None:
        objs = _parts(model)
        info = util.get_json(draft, P_PHOTO_MODEL, {})
        frame = Matrix.Identity(4)
    else:
        o = bpy.data.objects.get(model)
        if o is None:
            raise HPError("No photo model draft or object called '%s'" % model)
        objs = [o]
        info = util.get_json(o, P_PHOTO_MODEL, {})
        frame = Matrix.Translation(o.matrix_world.translation) @ \
            Matrix.Rotation(o.matrix_world.to_euler().z, 4, "Z")
    if not objs:
        raise HPError("Nothing to render yet")
    photo_path = photo_path or info.get("photo")
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    lo, hi = _eval_bounds(objs, dg)
    centre = (lo + hi) / 2
    radius = max((hi - lo).length / 2, 0.05)
    az, el = (math.radians(a) for a in VIEWS[view])
    local_dir = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    world_dir = (frame.to_3x3() @ local_dir).normalized()
    cam_data = bpy.data.cameras.new("hp photo check")
    cam_data.lens = 85
    cam = bpy.data.objects.new("hp photo check", cam_data)
    sc.collection.objects.link(cam)
    fov = 2 * math.atan(cam_data.sensor_width / 2 / cam_data.lens)
    dist = radius / math.sin(fov / 2) * 0.95
    cam.location = centre + world_dir * dist
    cam.rotation_euler = (-world_dir).to_track_quat("-Z", "Y").to_euler()
    r = sc.render
    disp = sc.display.shading
    hidden = {x.name: x.hide_render for x in bpy.data.objects}
    keep = {x.name for x in objs}
    old = (r.engine, sc.camera, r.filepath, r.resolution_x, r.resolution_y, r.film_transparent,
           r.image_settings.color_mode, disp.color_type, disp.light)
    out = os.path.abspath(out_path)
    tmp = os.path.splitext(out)[0] + " - model.png"
    draft_hidden = [p for p in objs if p.hide_render]
    try:
        for p in draft_hidden:
            p.hide_render = False
        r.engine = "BLENDER_WORKBENCH"
        sc.camera = cam
        disp.color_type = "MATERIAL"
        disp.light = "STUDIO"
        r.resolution_x = r.resolution_y = int(resolution_px)
        r.film_transparent = True
        r.image_settings.file_format = "PNG"
        r.image_settings.color_mode = "RGBA"
        for x in bpy.data.objects:
            x.hide_render = x.name not in keep and x.type != "CAMERA"
        r.filepath = tmp
        bpy.ops.render.render(write_still=True)
        rimg = bpy.data.images.load(tmp)
        H = rimg.size[1]
        a = np.array(rimg.pixels[:], dtype=np.float32).reshape(H, rimg.size[0], 4)
        a = a[:, :, :3] * a[:, :, 3:4] + (1 - a[:, :, 3:4])      # on white
        cols = [a]
        if photo_path and os.path.isfile(photo_path):
            pimg = bpy.data.images.load(photo_path)
            pw = max(1, int(round(pimg.size[0] * H / max(1, pimg.size[1]))))
            pimg.scale(pw, H)
            p = np.array(pimg.pixels[:], dtype=np.float32).reshape(H, pw, 4)[:, :, :3]
            bpy.data.images.remove(pimg)
            cols = [p, np.ones((H, 12, 3), dtype=np.float32), a]
        res = np.concatenate(cols, axis=1)
        W = res.shape[1]
        img = bpy.data.images.new("hp photo check", W, H)
        rgba = np.concatenate([res, np.ones((H, W, 1), dtype=np.float32)], axis=2)
        img.pixels.foreach_set(rgba.ravel())
        img.filepath_raw = out
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
        bpy.data.images.remove(rimg)
    finally:
        (r.engine, sc.camera, r.filepath, r.resolution_x, r.resolution_y, r.film_transparent,
         r.image_settings.color_mode, disp.color_type, disp.light) = old
        for x in bpy.data.objects:
            if x.name in hidden:
                x.hide_render = hidden[x.name]
        bpy.data.objects.remove(cam)
        bpy.data.cameras.remove(cam_data)
        if os.path.isfile(tmp):
            os.remove(tmp)
    note = "Left: the photo. Right: the model, seen %s." % view.replace("_", "-") if photo_path else \
        "The model, seen %s (no photo given)." % view.replace("_", "-")
    return util.report(image=out, view=view, size_cm=util.to_cm(list(hi - lo)), note=note)


def photo_models():
    """Photo model drafts that are not finished yet."""
    return [util.get_json(c, P_PHOTO_MODEL, {}).get("name") for c in bpy.data.collections
            if c.get(P_PHOTO_MODEL) is not None]
