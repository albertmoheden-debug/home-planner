# SPDX-License-Identifier: GPL-3.0-or-later
"""Wardrobes: a run of Geometry Nodes wardrobe frames ('HP Wardrobe v1') along a wall, with
hinged doors on each frame or sliding doors ('HP Sliding Doors v1') across the run.

Who decides what (as for kitchens):
- WHERE and WHAT: Python. A run is a list of frames (width and interior: Rail, Shelves or
  Drawers) along one wall segment, on the room's side, plus the kind of doors (Hinged,
  Sliding or None). It is stored on the scene ('hp_wardrobes').
- HOW IT LOOKS: the house styles 'Wardrobes' (fronts, handles, materials) and 'Sliding
  doors' (panel and frame materials, frame width).
"""

import math

import bpy

from . import geom, gn, kitchens, parts, util, walls
from . import naming as N
from .util import HPError

GROUP = "HP Wardrobe v1"
SLIDING_GROUP = "HP Sliding Doors v1"
MODIFIER = "HP Wardrobe"
SLIDING_MOD = "HP Sliding Doors"
P_WARDROBE = "hp_wardrobe"          # JSON: run, index, style, overrides
P_SLIDING = "hp_sliding_doors"      # JSON: run, style, overrides
P_RUNS = "hp_wardrobes"             # scene JSON: {run name: run definition}
INTERIORS = ("Rail", "Shelves", "Drawers")
DOORS = ("Hinged", "Sliding", "None")
FRONT_STYLES = ("Flat", "Shaker")
HANDLES = ("Bar", "Knob", "None")
STANDARD_WIDTHS = (50, 75, 100)
CT = 0.018
FT = 0.019
GAP = 0.003
TRACK = 0.08        # room in front of the frames for sliding doors

PARAMS = {
    "front_style": ("Front Style", "menu"),
    "handle": ("Handle", "menu"),
    "carcass_material": ("Carcass Material", "material"),
    "front_material": ("Front Material", "material"),
    "handle_material": ("Handle Material", "material"),
    "rail_material": ("Rail Material", "material"),
}
DEFAULTS = {"front_style": "Flat", "handle": "Bar", "carcass_material": "MAT Wardrobe White",
            "front_material": "MAT Wardrobe White", "handle_material": "MAT Kitchen Steel",
            "rail_material": "MAT Kitchen Steel"}
SLIDING_PARAMS = {
    "panel_material": ("Panel Material", "material"),
    "frame_material": ("Frame Material", "material"),
    "frame_width_cm": ("Frame Width", 0.01),
}
SLIDING_DEFAULTS = {"panel_material": "MAT Wardrobe White", "frame_material": "MAT Wardrobe Aluminium",
                    "frame_width_cm": 2.5}

WARDROBE = parts.Kind("wardrobe", "Wardrobe", GROUP, MODIFIER, P_WARDROBE, "hp_wardrobe_styles", "Wardrobes",
                      PARAMS, DEFAULTS, menus={"front_style": FRONT_STYLES, "handle": HANDLES},
                      words=("wardrobe", "closet"))
SLIDING = parts.Kind("sliding_doors", "Sliding doors", SLIDING_GROUP, SLIDING_MOD, P_SLIDING,
                     "hp_sliding_door_styles", "Sliding doors", SLIDING_PARAMS, SLIDING_DEFAULTS,
                     words=("sliding",))


# --- node groups -----------------------------------------------------------------------------

def _door(t, s, dw, dh, MF, MH, shaker, handle):
    """One hinged door with its hinge edge at x = 0 and its back at y = 0, reaching towards +x
    (s = 1) or -x (s = -1); the handle sits at the far edge."""
    mid = t.mul(dw, 0.5 * s)
    panel = t.box((dw, FT, dh), (mid, FT / 2, t.mul(dh, 0.5)))
    w = 0.07
    y = FT + 0.003
    frame = t.join(
        t.box((w, 0.006, dh), (t.mul(w / 2, s), y, t.mul(dh, 0.5))),
        t.box((w, 0.006, dh), (t.mul(t.sub(dw, w / 2), s), y, t.mul(dh, 0.5))),
        t.box((t.sub(dw, 2 * w), 0.006, w), (mid, y, w / 2)),
        t.box((t.sub(dw, 2 * w), 0.006, w), (mid, y, t.sub(dh, w / 2))))
    panel = t.material(t.join(panel, t.gswitch(shaker, t.join(), frame)), MF)
    hx = t.mul(t.sub(dw, 0.04), s)
    yb = t.add(FT, t.fswitch(shaker, 0.0, 0.006))
    hz = t.mul(dh, 0.5)
    bar = t.join(
        t.box((0.012, 0.012, 0.3), (hx, t.add(yb, 0.02), hz)),
        t.box((0.01, 0.014, 0.01), (hx, t.add(yb, 0.007), t.add(hz, 0.135))),
        t.box((0.01, 0.014, 0.01), (hx, t.add(yb, 0.007), t.sub(hz, 0.135))))
    knob = t.box((0.025, 0.025, 0.025), (hx, t.add(yb, 0.0125), hz))
    return t.join(panel, t.material(t.pick(handle, [bar, knob, t.join()]), MH))


def build_group():
    t = gn.Tree(GROUP)
    W = t.input("Width", "NodeSocketFloat", 1.0, 0.2, 1.5, "DISTANCE")
    D = t.input("Depth", "NodeSocketFloat", 0.58, 0.2, 1.0, "DISTANCE")
    H = t.input("Height", "NodeSocketFloat", 2.01, 0.5, 3.0, "DISTANCE")
    t.input("Interior", "NodeSocketMenu")
    NS = t.input("Shelves", "NodeSocketInt", 4, 1, 8)
    ND = t.input("Doors", "NodeSocketInt", 2, 0, 2, desc="Hinged doors on this frame (0: none)")
    OA = t.input("Open Angle", "NodeSocketFloat", 0.0, 0.0, math.radians(110), "ANGLE")
    t.input("Front Style", "NodeSocketMenu")
    t.input("Handle", "NodeSocketMenu")
    MC = t.input("Carcass Material", "NodeSocketMaterial")
    MF = t.input("Front Material", "NodeSocketMaterial")
    MH = t.input("Handle Material", "NodeSocketMaterial")
    MR = t.input("Rail Material", "NodeSocketMaterial")

    hd = t.mul(ND, 1.0)
    Dc = t.sub(D, t.fswitch(t.math("GREATER_THAN", hd, 0.5), 0.0, FT))   # hinged doors sit within the depth
    side_x = t.sub(t.mul(W, 0.5), CT / 2)
    iw = t.sub(W, 2 * CT)
    yc = t.mul(Dc, 0.5)
    carcass = t.material(t.join(
        t.box((CT, Dc, H), (t.mul(side_x, -1.0), yc, t.mul(H, 0.5))),
        t.box((CT, Dc, H), (side_x, yc, t.mul(H, 0.5))),
        t.box((iw, Dc, CT), (0.0, yc, 0.06 + CT / 2)),
        t.box((iw, 0.06, 0.06), (0.0, t.sub(Dc, 0.05), 0.03)),             # recessed plinth
        t.box((iw, Dc, CT), (0.0, yc, t.sub(H, CT / 2))),
        t.box((iw, 0.008, t.sub(H, 2 * CT + 0.06)), (0.0, 0.004, t.add(0.06 + CT, t.mul(t.sub(H, 2 * CT + 0.06), 0.5))))),
        MC)
    # interior
    inner_d = t.sub(Dc, 0.008)
    iy = t.add(0.008, t.mul(inner_d, 0.5))
    top_shelf_z = t.sub(H, 0.3)
    shelf = lambda z: t.box((iw, inner_d, CT), (0.0, iy, z))           # noqa: E731
    rail = t.material(t.box((iw, 0.025, 0.025), (0.0, iy, t.sub(top_shelf_z, 0.06))), MR)
    rail_interior = t.join(t.material(shelf(top_shelf_z), MC), rail)
    floor = 0.06 + CT
    pitch = t.div(t.sub(t.sub(H, CT), floor), t.add(NS, 1.0))
    shelves = t.material(t.stack(NS, (iw, inner_d, CT), (0.0, iy, t.add(floor, pitch)), (0.0, 0.0, pitch)), MC)
    # drawers: three inside the frame, under a shelf, with a rail above
    dw = t.sub(iw, 0.02)
    drawers = t.material(t.join(t.stack(3, (dw, t.sub(inner_d, 0.02), 0.18),
                                        (0.0, iy, t.add(floor, 0.1)), (0.0, 0.0, 0.2)),
                                shelf(t.add(floor, 0.62))), MC)
    drawer_interior = t.join(drawers, rail_interior)
    interior = t.pick(t.menu_index("Interior", list(INTERIORS)), [rail_interior, shelves, drawer_interior])

    # hinged doors: one or two, on the front edge of the frame, opening into the room
    style = t.menu_index("Front Style", list(FRONT_STYLES))
    handle = t.menu_index("Handle", list(HANDLES))
    shaker = t.is_index(style, 1)
    dh = t.sub(H, GAP)
    one_w = t.sub(W, GAP)
    two_w = t.sub(t.mul(W, 0.5), GAP)
    hinge_y = Dc
    one = t.move(_door(t, 1.0, one_w, dh, MF, MH, shaker, handle),
                 (t.add(t.mul(W, -0.5), GAP / 2), hinge_y, 0.0), rot_z=OA)
    two = t.join(
        t.move(_door(t, 1.0, two_w, dh, MF, MH, shaker, handle),
               (t.add(t.mul(W, -0.5), GAP / 2), hinge_y, 0.0), rot_z=OA),
        t.move(_door(t, -1.0, two_w, dh, MF, MH, shaker, handle),
               (t.sub(t.mul(W, 0.5), GAP / 2), hinge_y, 0.0), rot_z=t.mul(OA, -1.0)))
    doors = t.pick(hd, [t.join(), one, two])
    return t.output(t.join(carcass, interior, doors))


def build_sliding_group():
    """Sliding door panels across a run, on two tracks in front of the frames."""
    t = gn.Tree(SLIDING_GROUP)
    L = t.input("Length", "NodeSocketFloat", 2.0, 0.5, 6.0, "DISTANCE")
    H = t.input("Height", "NodeSocketFloat", 2.01, 0.5, 3.0, "DISTANCE")
    NP = t.input("Panels", "NodeSocketInt", 2, 2, 4)
    OP = t.input("Open", "NodeSocketFloat", 0.0, 0.0, 1.0, "FACTOR", "Slide every other panel aside")
    FW = t.input("Frame Width", "NodeSocketFloat", 0.025, 0.005, 0.08, "DISTANCE")
    MP = t.input("Panel Material", "NodeSocketMaterial")
    MF = t.input("Frame Material", "NodeSocketMaterial")
    layouts = []
    for n in (2, 3, 4):
        pw = t.add(t.div(L, float(n)), 0.02 if n > 1 else 0.0)        # panels overlap a little
        pieces = []
        for k in range(n):
            back = k % 2 == 0
            y = 0.02 if back else 0.055
            xc = t.add(t.mul(L, -0.5), t.add(t.mul(L, (k + 0.5) / n), 0.0))
            if not back:
                xc = t.sub(xc, t.mul(OP, t.div(L, float(n))))           # the front panels slide over the back ones
            panel = t.material(t.box((t.sub(pw, t.mul(FW, 2.0)), 0.01, t.sub(H, t.mul(FW, 2.0))),
                                     (xc, y, t.mul(H, 0.5))), MP)
            frame = t.material(t.join(
                t.box((FW, 0.025, H), (t.sub(xc, t.sub(t.mul(pw, 0.5), t.mul(FW, 0.5))), y, t.mul(H, 0.5))),
                t.box((FW, 0.025, H), (t.add(xc, t.sub(t.mul(pw, 0.5), t.mul(FW, 0.5))), y, t.mul(H, 0.5))),
                t.box((t.sub(pw, t.mul(FW, 2.0)), 0.025, FW), (xc, y, t.mul(FW, 0.5))),
                t.box((t.sub(pw, t.mul(FW, 2.0)), 0.025, FW), (xc, y, t.sub(H, t.mul(FW, 0.5))))), MF)
            pieces.append(t.join(panel, frame))
        layouts.append(t.join(*pieces))
    return t.output(t.pick(t.sub(NP, 2.0), layouts))


def _group(name, builder):
    ng = bpy.data.node_groups.get(name)
    return ng if ng is not None else builder()


def _materials():
    kitchens._materials()
    util.material("MAT Wardrobe White", util.hex_color("#f2f1ed"), 0.4).use_fake_user = True
    m = util.material("MAT Wardrobe Aluminium", util.hex_color("#b9bbbc"), 0.3)
    m.use_fake_user = True
    b = util.principled(m)
    if b is not None and "Metallic" in b.inputs:
        b.inputs["Metallic"].default_value = 1.0


# --- runs ------------------------------------------------------------------------------------

def _runs():
    return util.get_json(bpy.context.scene, P_RUNS, {}) or {}


def _save_runs(reg):
    util.set_json(bpy.context.scene, P_RUNS, reg)


def _module(item):
    """A frame from 100, (100, 'Shelves'), (100, 'Shelves', 5) or a dict."""
    if isinstance(item, dict):
        m = dict(item)
    elif isinstance(item, (list, tuple)):
        m = {"width_cm": item[0]}
        if len(item) > 1:
            m["interior"] = item[1]
        if len(item) > 2:
            m["shelves"] = item[2]
    else:
        m = {"width_cm": item}
    try:
        m["width_cm"] = float(m["width_cm"])
    except (KeyError, TypeError, ValueError):
        raise HPError("A wardrobe frame needs a width in cm, e.g. 100 or (50, 'Shelves')") from None
    if not 20 <= m["width_cm"] <= 150:
        raise HPError("Frame width %g cm: use 20-150 cm (standard: %s)" % (m["width_cm"], list(STANDARD_WIDTHS)))
    m["interior"] = str(m.get("interior", "Rail")).capitalize()
    if m["interior"] not in INTERIORS:
        raise HPError("Interior '%s': use one of %s" % (m["interior"], list(INTERIORS)))
    m["shelves"] = int(m.get("shelves", 4))
    if not 1 <= m["shelves"] <= 8:
        raise HPError("A frame has 1-8 shelves")
    return {"width_cm": m["width_cm"], "interior": m["interior"], "shelves": m["shelves"]}


def _check_fits(run):
    total = sum(m["width_cm"] for m in run["modules"])
    seg = kitchens._seg_length(run)
    if run["offset_cm"] < -1e-6 or run["offset_cm"] + total > seg + 1e-6:
        raise HPError("The wardrobe (%g cm from %g cm) does not fit the wall segment (%g cm long)"
                      % (total, run["offset_cm"], seg))


def _parts_of(name):
    frames = sorted((o for o in WARDROBE.objects() if util.get_json(o, P_WARDROBE)["run"] == name),
                    key=lambda o: util.get_json(o, P_WARDROBE)["index"])
    sliding = next((o for o in SLIDING.objects() if util.get_json(o, P_SLIDING)["run"] == name), None)
    return frames, sliding


def _new(label, kind, mod_name, group, prop, data, room):
    o = bpy.data.objects.new(util.unique_object_name(label), bpy.data.meshes.new(label))
    util.get_collection("Wardrobes", util.top(N.HOUSE)).objects.link(o)
    mod = o.modifiers.new(mod_name, "NODES")
    mod.node_group = group
    util.set_json(o, prop, data)
    o[N.P_KIND] = kind
    if room:
        o[N.P_ROOM] = room
    o.lock_location = o.lock_rotation = o.lock_scale = (True, True, True)
    return o


def _sync(name):
    run = _runs()[name]
    frames, sliding = _parts_of(name)
    for o in frames[len(run["modules"]):]:
        bpy.data.objects.remove(o)
    for k in range(len(frames), len(run["modules"])):
        o = _new(N.item_name("Wardrobe", run["room"] or name), "wardrobe", MODIFIER, _group(GROUP, build_group),
                 P_WARDROBE, {"run": name, "index": k, "style": run["style"], "overrides": {}}, run["room"])
        WARDROBE.apply_style(o, util.get_json(o, P_WARDROBE))
    if run["doors"] == "Sliding" and sliding is None:
        o = _new(N.item_name("Sliding doors", run["room"] or name), "sliding_doors", SLIDING_MOD,
                 _group(SLIDING_GROUP, build_sliding_group), P_SLIDING,
                 {"run": name, "style": run["sliding_style"], "overrides": {}}, run["room"])
        SLIDING.apply_style(o, util.get_json(o, P_SLIDING))
    elif run["doors"] != "Sliding" and sliding is not None:
        bpy.data.objects.remove(sliding)


def _layout(name):
    run = _runs()[name]
    _sync(name)
    frames, sliding = _parts_of(name)
    wobj, face, direction, rot = kitchens._frame(run)
    z0 = wobj.matrix_world.translation.z
    depth = run["depth_cm"] * util.CM
    for o in frames:
        k = util.get_json(o, P_WARDROBE)["index"]
        m = run["modules"][k]
        s = (run["offset_cm"] + sum(x["width_cm"] for x in run["modules"][:k]) + m["width_cm"] / 2.0) * util.CM
        p = geom.add(face, geom.mul(direction, s))
        o.location = (p[0], p[1], z0)
        o.rotation_euler = (0.0, 0.0, rot)
        mod = WARDROBE.mod(o)
        gn.set_input(mod, "Width", m["width_cm"] * util.CM)
        gn.set_input(mod, "Depth", depth)
        gn.set_input(mod, "Height", run["height_cm"] * util.CM)
        gn.set_input(mod, "Interior", m["interior"])
        gn.set_input(mod, "Shelves", m["shelves"])
        gn.set_input(mod, "Doors", (1 if m["width_cm"] <= 60 else 2) if run["doors"] == "Hinged" else 0)
        o.update_tag()
    if sliding is not None:
        total = sum(m["width_cm"] for m in run["modules"])
        p = geom.add(face, geom.mul(direction, (run["offset_cm"] + total / 2.0) * util.CM))
        # the frames are depth deep; the doors run on two tracks in front of them
        n = geom.mul(geom.left_normal(direction), 1.0 if run["side"] > 0 else -1.0)
        p = geom.add(p, geom.mul(n, depth))
        sliding.location = (p[0], p[1], z0)
        sliding.rotation_euler = (0.0, 0.0, rot)
        mod = SLIDING.mod(sliding)
        gn.set_input(mod, "Length", total * util.CM)
        gn.set_input(mod, "Height", run["height_cm"] * util.CM)
        gn.set_input(mod, "Panels", max(2, min(4, round(total / 100.0))))
        sliding.update_tag()


def refresh_all():
    for name in list(_runs()):
        try:
            _layout(name)
        except HPError:
            pass


parts.ON_CHANGE["wardrobe"] = refresh_all


# --- commands --------------------------------------------------------------------------------

def add_wardrobe(wall, segment, offset_cm, modules, doors="Hinged", room=None, height_cm=201.0, depth_cm=58.0,
                 house_style="Wardrobes", sliding_style="Sliding doors", name=None):
    """Put a wardrobe along one wall segment: frames side by side, with doors.

    modules: frames from offset_cm along the segment, e.g. [100, (50, "Shelves"), (100, "Drawers")].
      A plain number is a frame with a clothes rail. Interiors: Rail, Shelves (with a third
      value for the number of shelves, 1-8) and Drawers (three drawers and a rail above).
      Standard widths (IKEA PAX): 50, 75, 100 cm; heights 201 or 236 cm; depth 58 (or 35).
    doors: 'Hinged' (one door on frames up to 60 cm, two on wider ones), 'Sliding' (panels
      across the whole run, on tracks in front of the frames) or 'None'.
    room: needed when the wall has a room on both sides.
    """
    if doors not in DOORS:
        raise HPError("doors must be one of %s" % list(DOORS))
    mods = [_module(m) for m in modules]
    if not mods:
        raise HPError("A wardrobe needs at least one frame")
    length = sum(m["width_cm"] for m in mods)
    side, room = kitchens._room_side(wall, segment, offset_cm, length, room)
    label = name or N.item_name("Wardrobe", room)
    reg = _runs()
    if label in reg:
        label = N.unique(label, set(reg))
    run = {"wall": util.obj(wall).name, "segment": int(segment), "side": side, "room": room,
           "offset_cm": float(offset_cm), "modules": mods, "doors": doors, "height_cm": float(height_cm),
           "depth_cm": float(depth_cm), "style": house_style, "sliding_style": sliding_style}
    _check_fits(run)
    _materials()
    reg[label] = run
    _save_runs(reg)
    try:
        _layout(label)
    except Exception:
        remove_wardrobe(label)
        raise
    bpy.context.view_layer.update()
    return wardrobe_info(label)


def _run_name(name):
    reg = _runs()
    if name in reg:
        return name
    o = bpy.data.objects.get(name)
    d = (util.get_json(o, P_WARDROBE) or util.get_json(o, P_SLIDING)) if o is not None else None
    if d and d.get("run") in reg:
        return d["run"]
    raise HPError("No wardrobe '%s'. Wardrobes: %s" % (name, list(reg)))


def remove_wardrobe(name):
    """Remove a wardrobe run and all its frames and doors."""
    run_name = name if name in _runs() else _run_name(name)
    frames, sliding = _parts_of(run_name)
    for o in frames + ([sliding] if sliding else []):
        bpy.data.objects.remove(o)
    reg = _runs()
    reg.pop(run_name, None)
    _save_runs(reg)
    return util.report(removed=run_name)


def set_wardrobe(name, doors=None, height_cm=None, depth_cm=None, offset_cm=None):
    """Change a whole wardrobe run: its doors ('Hinged', 'Sliding', 'None'), height, depth or start."""
    run_name = _run_name(name)
    reg = _runs()
    run = reg[run_name]
    if doors is not None:
        if doors not in DOORS:
            raise HPError("doors must be one of %s" % list(DOORS))
        run["doors"] = doors
    for key, v in (("height_cm", height_cm), ("depth_cm", depth_cm), ("offset_cm", offset_cm)):
        if v is not None:
            run[key] = float(v)
    _check_fits(run)
    _save_runs(reg)
    _layout(run_name)
    bpy.context.view_layer.update()
    return wardrobe_info(run_name)


def _depth_with_doors(run):
    return run["depth_cm"] + (TRACK * 100 if run["doors"] == "Sliding" else 0.0)


def _warnings(name):
    from . import doors as door_mod
    run = _runs()[name]
    out = []
    wobj = util.obj(run["wall"])
    ops = [op for op in util.get_json(wobj, N.P_WALL)["openings"] if op["segment"] == run["segment"]]
    u0, u1 = run["offset_cm"], run["offset_cm"] + sum(m["width_cm"] for m in run["modules"])
    for op in ops:
        if op["offset_cm"] < u1 and op["offset_cm"] + op["width_cm"] > u0 and op.get("sill_cm", 0.0) < run["height_cm"]:
            out.append("The wardrobe (%g-%g cm) covers a %s opening (%g-%g cm)"
                       % (u0, u1, op.get("kind", "wall"), op["offset_cm"], op["offset_cm"] + op["width_cm"]))
    for quad, _za, _zb, cname in fixtures(name):
        for poly, _z0, _z1, dname in door_mod.swing_areas():
            if geom.convex_overlap_depth(quad, poly) > 0.01:
                out.append("%s is in the swing of %s" % (cname, dname))
    return out


def wardrobe_info(name):
    """A wardrobe run: its frames (with the object of each), doors, sizes and warnings."""
    run_name = _run_name(name)
    run = _runs()[run_name]
    frames, sliding = _parts_of(run_name)
    objs = {util.get_json(o, P_WARDROBE)["index"]: o.name for o in frames}
    info = dict(run)
    info["modules"] = [dict(m, object=objs.get(k)) for k, m in enumerate(run["modules"])]
    info["length_cm"] = sum(m["width_cm"] for m in run["modules"])
    info["depth_with_doors_cm"] = _depth_with_doors(run)
    info["sliding_doors_object"] = sliding.name if sliding else None
    info["objects"] = [o.name for o in frames] + ([sliding.name] if sliding else [])
    info["warnings"] = _warnings(run_name)
    return util.report(wardrobe=run_name, **info)


def wardrobes():
    return [wardrobe_info(n) for n in _runs()]


def fixtures(name=None):
    """Footprints of visible wardrobes for collision checks: (quad, z0, z1, object name)."""
    out = []
    for nm, run in _runs().items():
        if name and nm != name:
            continue
        frames, sliding = _parts_of(nm)
        for o in frames:
            if not o.visible_get():
                continue
            m = run["modules"][util.get_json(o, P_WARDROBE)["index"]]
            out.append(kitchens._box(o, m["width_cm"] * util.CM, _depth_with_doors(run) * util.CM,
                                     run["height_cm"] * util.CM))
    return out


# --- one part --------------------------------------------------------------------------------

def _kind_of(o):
    return WARDROBE if util.get_json(o, P_WARDROBE) else SLIDING


def set_part(name, width_cm=None, interior=None, shelves=None, open_angle_deg=None, open=None, **params):  # noqa: A002
    """Change one wardrobe frame: width_cm and interior ('Rail', 'Shelves', 'Drawers', with
    shelves=) change the run; open_angle_deg opens its hinged doors; look values are its own.
    For sliding doors: open (0-1) slides them aside; look values (panel_material, ...)."""
    o = util.obj(name)
    kind = _kind_of(o)
    o, d = kind.get(name)
    if kind is WARDROBE and (width_cm is not None or interior is not None or shelves is not None):
        reg = _runs()
        run = reg[d["run"]]
        m = dict(run["modules"][d["index"]])
        if width_cm is not None:
            m["width_cm"] = width_cm
        if interior is not None:
            m["interior"] = interior
        if shelves is not None:
            m["shelves"] = shelves
        run["modules"][d["index"]] = _module(m)
        _check_fits(run)
        _save_runs(reg)
    if open_angle_deg is not None and kind is WARDROBE:
        gn.set_input(WARDROBE.mod(o), "Open Angle", math.radians(max(0.0, min(110.0, open_angle_deg))))
    if open is not None and kind is SLIDING:
        gn.set_input(SLIDING.mod(o), "Open", max(0.0, min(1.0, float(open))))
    if params:
        kind.set_own(o, d, params)
    _layout(d["run"])
    bpy.context.view_layer.update()
    return info(o.name)


def reset_part(name):
    o = util.obj(name)
    kind = _kind_of(o)
    kind.reset(name)
    _layout(util.get_json(o, kind.prop)["run"])
    return info(name)


def info(name):
    o = util.obj(name)
    kind = _kind_of(o)
    o, d = kind.get(name)
    run = _runs().get(d["run"], {})
    out = {"wardrobe": d["run"], "house_style": d["style"], "own_values": d.get("overrides", {}),
           "values": {p: kind.from_node(p, kind.mod(o)) for p in kind.params}}
    if kind is WARDROBE and run:
        out.update(index=d["index"], doors=run["doors"], **run["modules"][d["index"]])
        out["open_angle_deg"] = round(math.degrees(gn.get_input(WARDROBE.mod(o), "Open Angle")), 1)
    else:
        out["open"] = round(gn.get_input(SLIDING.mod(o), "Open"), 2)
    return util.report(object=o.name, **{kind.kind: out})


def check_issues(fix=None):
    issues = []
    for nm, run in _runs().items():
        try:
            walls.segment_frame(run["wall"], run["segment"])
        except HPError as e:
            issues.append({"wardrobe": nm, "problem": str(e)})
            continue
        if fix:
            _layout(nm)
    return issues


_api = {"set_part": staticmethod(set_part), "reset_part": staticmethod(reset_part), "info": staticmethod(info)}
WARDROBE.module = type("_WardrobeModule", (), dict(_api, check_issues=staticmethod(check_issues)))
SLIDING.module = type("_SlidingModule", (), dict(_api, check_issues=staticmethod(lambda fix=None: [])))
