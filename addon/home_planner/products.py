# SPDX-License-Identifier: GPL-3.0-or-later
"""Place real products: import the maker's 3D model, check it against the product page.

Sizes are (width, depth, height) in cm as the product page states them. Width runs along
the object's X axis, depth along Y (front of the product faces -Y) and height along Z.
"""

import math
import os

import bpy
from mathutils import Matrix, Vector

from . import util
from . import naming as N
from .util import HPError

IMPORTERS = {
    ".glb": ("import_scene", "gltf", "filepath"),
    ".gltf": ("import_scene", "gltf", "filepath"),
    ".obj": ("wm", "obj_import", "filepath"),
    ".fbx": ("import_scene", "fbx", "filepath"),
    ".usd": ("wm", "usd_import", "filepath"),
    ".usdz": ("wm", "usd_import", "filepath"),
    ".usdc": ("wm", "usd_import", "filepath"),
    ".stl": ("wm", "stl_import", "filepath"),
    ".dae": ("wm", "collada_import", "filepath"),
}
UNIT_FACTORS = {"m read as cm (x100)": 100.0, "mm read as cm (x0.1)": 0.1, "cm read as m (x0.01)": 0.01,
                "inch (x2.54)": 2.54, "x10": 10.0}


def _import_parts(path):
    ext = os.path.splitext(path)[1].lower()
    if ext not in IMPORTERS:
        raise HPError("Cannot import '%s' files. Supported: %s" % (ext, ", ".join(sorted(IMPORTERS))))
    mod, op, arg = IMPORTERS[ext]
    before = set(bpy.data.objects)
    tmp = bpy.data.collections.new("hp import")
    bpy.context.scene.collection.children.link(tmp)
    lc = _layer_collection(bpy.context.view_layer.layer_collection, tmp)
    prev = bpy.context.view_layer.active_layer_collection
    bpy.context.view_layer.active_layer_collection = lc
    try:
        getattr(getattr(bpy.ops, mod), op)(**{arg: path})
    except Exception as e:
        raise HPError("Import failed for %s: %s" % (path, e)) from None
    finally:
        bpy.context.view_layer.active_layer_collection = prev
    new = [o for o in bpy.data.objects if o not in before]
    if not new:
        raise HPError("The file had no objects: %s" % path)
    return new, tmp


def _layer_collection(lc, coll):
    if lc.collection == coll:
        return lc
    for c in lc.children:
        r = _layer_collection(c, coll)
        if r:
            return r
    return None


def merge_parts(objs, name):
    """Join a multi-part model into one mesh object, keeping look, materials and world position.

    Follows the playbook method: bake each evaluated part to a mesh, carry the part's own
    transform into the vertices, then join. Returns the new object (origin at world 0).
    """
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    meshes = []
    for o in objs:
        if o.type not in {"MESH", "CURVE", "SURFACE", "FONT", "META"}:
            continue
        ev = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
        for i, s in enumerate(o.material_slots):
            if s.link == "OBJECT" and i < len(me.materials):
                me.materials[i] = s.material
        me.transform(o.matrix_world)
        meshes.append(me)
    if not meshes:
        raise HPError("The model has no geometry")
    target = bpy.data.objects.new(name, meshes[0])
    bpy.context.scene.collection.objects.link(target)
    others = []
    for me in meshes[1:]:
        t = bpy.data.objects.new("hp part", me)
        bpy.context.scene.collection.objects.link(t)
        others.append(t)
    if others:
        with bpy.context.temp_override(active_object=target, object=target,
                                       selected_objects=others + [target],
                                       selected_editable_objects=others + [target]):
            bpy.ops.object.join()
    me = target.data
    if me.uv_layers:
        me.uv_layers.active_index = 0
        me.uv_layers[0].active_render = True
    me.name = name
    bpy.context.scene.collection.objects.unlink(target)
    return target


def _remove(objs, coll=None):
    datas = {o.data for o in objs if o.data is not None}
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)
    for d in datas:
        if getattr(d, "users", 1) == 0:
            try:
                if isinstance(d, bpy.types.Mesh):
                    bpy.data.meshes.remove(d)
                elif isinstance(d, bpy.types.Curve):
                    bpy.data.curves.remove(d)
                elif isinstance(d, bpy.types.Light):
                    bpy.data.lights.remove(d)
                elif isinstance(d, bpy.types.Camera):
                    bpy.data.cameras.remove(d)
            except ReferenceError:
                pass
    if coll is not None:
        bpy.data.collections.remove(coll)


def _centre_bottom(me):
    """Move mesh so its bounding box is centred on X/Y with its bottom at Z = 0."""
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    off = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)))
    me.transform(Matrix.Translation(-off))
    return [max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)]


def compare_size(model_cm, size_cm, tolerance_cm=1.0):
    """Compare model size (w, d, h) with the product page. Pure function, no bpy.

    Returns dict with deviation, flags, suggested unit factor and whether width and depth
    look swapped. A product page value of 0 or None means 'not stated' and is skipped.
    """
    flags = []
    factor = None
    ref = [s if s else None for s in size_cm]
    known = [(m, s) for m, s in zip(model_cm, ref) if s]
    if known:
        ratios = [m / s for m, s in known if s]
        for label, f in UNIT_FACTORS.items():
            if all(abs(r / f - 1.0) < 0.03 for r in ratios):
                factor = f
                flags.append("model looks like wrong units (%s); scaled by %g" % (label, 1.0 / f))
                break
    m = [x / factor for x in model_cm] if factor else list(model_cm)
    swapped = False
    if ref[0] and ref[1]:
        straight = abs(m[0] - ref[0]) + abs(m[1] - ref[1])
        cross = abs(m[1] - ref[0]) + abs(m[0] - ref[1])
        if cross + 1e-6 < straight and abs(ref[0] - ref[1]) > tolerance_cm:
            swapped = True
            m = [m[1], m[0], m[2]]
            flags.append("model width and depth were swapped; rotated 90 degrees")
    dev = [round(a - b, 1) if b else None for a, b in zip(m, ref)]
    names = ("width", "depth", "height")
    for n, d, b in zip(names, dev, ref):
        if d is not None and abs(d) > tolerance_cm:
            flags.append("%s differs by %+.1f cm from the product page (%g cm)" % (n, d, b))
    status = "model deviates" if any(d is not None and abs(d) > tolerance_cm for d in dev) else "model ok"
    return {"model_cm": [round(x, 1) for x in m], "deviation_cm": dev, "flags": flags,
            "unit_factor": factor, "swapped": swapped, "status": status}


def _size_box(name, size_cm):
    w, d, h = [max(s or 1.0, 0.5) for s in size_cm]
    me = util.link_box_mesh(name, util.cm([w, d, h]))
    me.materials.append(util.material("MAT Size Box", util.hex_color("#c9c4bb"), 0.9))
    return me


def _label(o, text, height_m):
    cu = bpy.data.curves.new(N.join(N.LABEL_PREFIX, o.name), type="FONT")
    cu.body = text
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.size = 0.08
    t = bpy.data.objects.new(cu.name, cu)
    t.parent = o
    t.location = (0, 0, height_m + 0.002)
    t.hide_render = True
    t.hide_select = True
    t[N.P_KIND] = "label"
    for c in o.users_collection:
        c.objects.link(t)
    return t


def _existing_mesh(path):
    for me in bpy.data.meshes:
        if me.get(N.P_MODEL) == path and me.get("hp_unit_factor_applied") is not None:
            return me
    return None


def place_product(name, room=None, size_cm=None, model_path=None, location_cm=(0.0, 0.0), rotation_deg=0.0,
                  group=N.DEFAULT_GROUP, source_url="", z_cm=0.0, tolerance_cm=1.0, fit_to_size=False,
                  label=None):
    """Put a real product in a room.

    name: what the user calls it, e.g. 'KIVIK 3-seat sofa'. The object becomes
    '<name> · <room>'.
    size_cm: (width, depth, height) from the product page. Use 0 for a value the page
    does not state.
    model_path: the maker's 3D model on this computer. Without it a size box with the
    product name is placed instead.
    Multi-part models are merged into one object. Repeated products reuse one mesh.
    The product is locked to the floor (moves in X/Y, turns around Z).
    """
    if size_cm is None and model_path is None:
        raise HPError("Give size_cm from the product page, a model_path, or both")
    size_cm = list(size_cm) if size_cm else [0.0, 0.0, 0.0]
    if len(size_cm) != 3:
        raise HPError("size_cm must be (width, depth, height)")
    oname = util.unique_object_name(N.item_name(name, room))
    result = {}
    if model_path:
        path = os.path.abspath(model_path)
        if not os.path.isfile(path):
            raise HPError("Model file not found: %s" % path)
        me = _existing_mesh(path)
        if me is None:
            parts, tmp = _import_parts(path)
            merged = merge_parts(parts, oname)
            _remove(parts, tmp)
            me = merged.data
            bpy.data.objects.remove(merged)
            raw = _centre_bottom(me)
            cmp_ = compare_size([x * 100 for x in raw], size_cm, tolerance_cm)
            fix = Matrix.Identity(4)
            if cmp_["unit_factor"]:
                fix = Matrix.Scale(1.0 / cmp_["unit_factor"], 4)
            if cmp_["swapped"]:
                fix = Matrix.Rotation(math.radians(90), 4, "Z") @ fix
            me.transform(fix)
            if fit_to_size and cmp_["status"] == "model deviates":
                m = cmp_["model_cm"]
                sc = [(s / mm) if s and mm else 1.0 for s, mm in zip(size_cm, m)]
                me.transform(Matrix.Diagonal((*sc, 1.0)))
                cmp_["flags"].append("scaled to the product page size (fit_to_size)")
            _centre_bottom(me)
            me[N.P_MODEL] = path
            me["hp_unit_factor_applied"] = cmp_["unit_factor"] or 1.0
            me["hp_flags_on_import"] = "; ".join(cmp_["flags"])
        else:
            result["reused_mesh"] = me.name
        dims = _mesh_size_cm(me)
        cmp_ = compare_size(dims, size_cm, tolerance_cm)
        prior = me.get("hp_flags_on_import", "")
        flags = [f for f in prior.split("; ") if f and "differs" not in f] + \
                [f for f in cmp_["flags"] if "differs" in f]
        status = cmp_["status"] if any(size_cm) else "model ok (no product page size given)"
        o = bpy.data.objects.new(oname, me)
        o[N.P_MODEL] = path
        o[N.P_MODEL_SIZE] = [round(x, 1) for x in dims]
        o[N.P_DEVIATION] = [d if d is not None else 0.0 for d in cmp_["deviation_cm"]]
    else:
        me = _size_box(oname, size_cm)
        o = bpy.data.objects.new(oname, me)
        status = "size box"
        flags = ["no 3D model: size box from the product page"]
    put_product(o, size_cm, status, flags, room, group, location_cm, rotation_deg, z_cm, source_url)
    if status == "size box":
        _label(o, label or name, size_cm[2] * util.CM if size_cm[2] else 0.01)
    result.update(object=o.name, status=status, flags=flags, size_cm=o[N.P_SIZE],
                  model_size_cm=list(o.get(N.P_MODEL_SIZE, size_cm)))
    return util.report(**result)


def put_product(o, size_cm, status, flags, room, group, location_cm, rotation_deg, z_cm=0.0, source_url=""):
    """Tag o as a product and put it in the room: shared by real products and photo models."""
    o[N.P_KIND] = "product"
    o[N.P_SIZE] = [float(s) for s in size_cm]
    o[N.P_STATUS] = status
    o[N.P_FLAGS] = "; ".join(flags)
    o[N.P_SOURCE] = source_url or ""
    o[N.P_MOVABLE] = True
    if room:
        o[N.P_ROOM] = room
    util.group_collection(group, room).objects.link(o)
    o.location = (location_cm[0] * util.CM, location_cm[1] * util.CM, z_cm * util.CM)
    o.rotation_euler = (0.0, 0.0, math.radians(rotation_deg))
    lock_to_floor(o)


def _mesh_size_cm(me):
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    return [(max(a) - min(a)) * 100.0 for a in (xs, ys, zs)]


def lock_to_floor(o):
    o.lock_location = (False, False, True)
    o.lock_rotation = (True, True, False)
    o.lock_scale = (True, True, True)
    o[N.P_MOVABLE] = True


def products(room=None):
    out = []
    for o in bpy.data.objects:
        if o.get(N.P_KIND) != "product":
            continue
        if room and o.get(N.P_ROOM) != room:
            continue
        out.append({"object": o.name, "room": o.get(N.P_ROOM), "status": o.get(N.P_STATUS),
                    "size_cm": list(o.get(N.P_SIZE, [])), "flags": o.get(N.P_FLAGS, ""),
                    "location_cm": util.to_cm(list(o.location[:2])),
                    "rotation_deg": round(math.degrees(o.rotation_euler.z), 1)})
    return out
