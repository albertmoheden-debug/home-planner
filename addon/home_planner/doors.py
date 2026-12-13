# SPDX-License-Identifier: GPL-3.0-or-later
"""Doors: a Geometry Nodes door ('HP Door v1') placed in a wall opening.

Who decides what:
- WHERE: the wall's opening (walls.py) is the truth for position, width and height.
  Commands keep the door and the hole in step; check() finds and fixes drift.
- HOW IT LOOKS: the node group's inputs (style, panels, frame, architraves, materials).
  A house style (e.g. 'Interior doors') holds shared values; a door can override some.
"""

import math

import bpy
from mathutils import Vector

from . import geom, gn, parts, util, walls
from . import naming as N
from .util import HPError

GROUP = "HP Door v1"
BUILD = 2                   # raise when the group changes inside: saved houses are rebuilt on open
PANEL_RAISE = 0.015
P_DOOR = "hp_door"          # JSON: wall, opening, style, overrides
P_STYLES = "hp_styles"      # scene JSON: {style name: {param: value}}
DEFAULT_STYLE = "Interior doors"
STYLES = ("Flat", "Panels", "Glass")

# AI parameter -> (node input, factor from the AI's unit to the node's unit)
STYLE_PARAMS = {
    "style": ("Style", "menu"),
    "panels": ("Panels", "int"),
    "frame_width_cm": ("Frame Width", 0.01),
    "architrave_width_cm": ("Architrave Width", 0.01),
    "architrave_thickness_cm": ("Architrave Thickness", 0.01),
    "leaf_thickness_cm": ("Leaf Thickness", 0.01),
    "handle_height_cm": ("Handle Height", 0.01),
    "frame_material": ("Frame Material", "material"),
    "leaf_material": ("Leaf Material", "material"),
    "glass_material": ("Glass Material", "material"),
    "handle_material": ("Handle Material", "material"),
}
DEFAULT_STYLE_VALUES = {"style": "Flat", "panels": 3, "frame_width_cm": 4.5, "architrave_width_cm": 5.6,
                        "architrave_thickness_cm": 1.2, "leaf_thickness_cm": 4.0, "handle_height_cm": 105.0,
                        "frame_material": "MAT Door White", "leaf_material": "MAT Door White",
                        "glass_material": "MAT Door Glass", "handle_material": "MAT Door Handle"}
LEAF_GAP = 0.003            # each side, metres
FLOOR_GAP = 0.01

KIND = parts.Kind("door", "Door", GROUP, "HP Door", P_DOOR, P_STYLES, DEFAULT_STYLE, STYLE_PARAMS,
                  DEFAULT_STYLE_VALUES, menus={"style": STYLES}, words=("door",))


# --- the node group ------------------------------------------------------------------------

def build_group():
    t = gn.Tree(GROUP)
    W = t.input("Width", "NodeSocketFloat", 0.9, 0.4, 3.0, "DISTANCE", "Wall opening width")
    H = t.input("Height", "NodeSocketFloat", 2.1, 1.5, 3.0, "DISTANCE", "Wall opening height")
    T = t.input("Wall Thickness", "NodeSocketFloat", 0.12, 0.05, 0.6, "DISTANCE")
    t.input("Style", "NodeSocketMenu", desc="Door leaf style")
    NP = t.input("Panels", "NodeSocketInt", 3, 1, 6)
    FW = t.input("Frame Width", "NodeSocketFloat", 0.045, 0.02, 0.1, "DISTANCE")
    AW = t.input("Architrave Width", "NodeSocketFloat", 0.056, 0.0, 0.2, "DISTANCE")
    AT = t.input("Architrave Thickness", "NodeSocketFloat", 0.012, 0.0, 0.05, "DISTANCE")
    LT = t.input("Leaf Thickness", "NodeSocketFloat", 0.04, 0.02, 0.08, "DISTANCE")
    HX = t.input("Hinge At +X", "NodeSocketBool", False)
    OY = t.input("Opens To +Y", "NodeSocketBool", True)
    OA = t.input("Open Angle", "NodeSocketFloat", 0.0, 0.0, math.pi, "ANGLE")
    HH = t.input("Handle Height", "NodeSocketFloat", 1.05, 0.7, 1.4, "DISTANCE")
    MF = t.input("Frame Material", "NodeSocketMaterial")
    ML = t.input("Leaf Material", "NodeSocketMaterial")
    MG = t.input("Glass Material", "NodeSocketMaterial")
    MH = t.input("Handle Material", "NodeSocketMaterial")

    half_w = t.mul(W, 0.5)
    # frame (karm): two jambs and a head, as deep as the wall
    jamb_x = t.sub(half_w, t.mul(FW, 0.5))
    frame = t.join(
        t.box((FW, T, H), (t.mul(jamb_x, -1.0), 0.0, t.mul(H, 0.5))),
        t.box((FW, T, H), (jamb_x, 0.0, t.mul(H, 0.5))),
        t.box((t.sub(W, t.mul(FW, 2.0)), T, FW), (0.0, 0.0, t.sub(H, t.mul(FW, 0.5)))))
    # architraves (foder) on both wall faces
    inner = t.sub(half_w, t.mul(FW, 0.5))
    ax = t.add(inner, t.mul(AW, 0.5))
    a_top = t.add(t.sub(H, t.mul(FW, 0.5)), AW)
    sides = []
    for ys in (1.0, -1.0):
        y = t.mul(t.add(t.mul(T, 0.5), t.mul(AT, 0.5)), ys)
        side_h = t.sub(a_top, AW)          # the head piece covers the corners: no overlapping boxes
        sides += [t.box((AW, AT, side_h), (t.mul(ax, -1.0), y, t.mul(side_h, 0.5))),
                  t.box((AW, AT, side_h), (ax, y, t.mul(side_h, 0.5))),
                  t.box((t.add(t.mul(inner, 2.0), t.mul(AW, 2.0)), AT, AW),
                        (0.0, y, t.sub(a_top, t.mul(AW, 0.5))))]
    frame = t.material(t.join(frame, *sides), MF)

    # leaf, built with the hinge at x = 0 and extending towards +x (sx = 1) or -x (sx = -1)
    sx = t.mul(t.sign(HX), -1.0)
    sy = t.sign(OY)
    lw = t.sub(t.sub(W, t.mul(FW, 2.0)), 2 * LEAF_GAP)
    lh = t.sub(t.sub(H, FW), FLOOR_GAP + 0.002)
    cx = t.mul(sx, t.mul(lw, 0.5))
    cz = t.add(FLOOR_GAP, t.mul(lh, 0.5))
    flat = t.box((lw, LT, lh), (cx, 0.0, cz))
    # panels: raised panels with sloping edges on both faces (the slopes show in solid view)
    gap = 0.1
    ph = t.div(t.sub(lh, t.mul(t.add(NP, 1.0), gap)), NP)
    pw = t.sub(lw, 0.24)
    pz0 = t.add(FLOOR_GAP + gap, t.mul(ph, 0.5))
    step = t.add(ph, gap)
    pan = []
    for ys in (1.0, -1.0):
        y = t.mul(t.add(t.mul(LT, 0.5), PANEL_RAISE / 2), ys)
        pan.append(t.stack(NP, (pw, PANEL_RAISE, ph), (cx, y, pz0), (0.0, 0.0, step),
                           bevel_face="+y" if ys > 0 else "-y", bevel_scale=0.9))
    panels = t.join(flat, *pan)
    # glass: stiles, rails and a pane
    rail_b, rail_t, stile = 0.35, 0.12, 0.12
    sxx = t.sub(t.mul(lw, 0.5), stile / 2)
    pane_h = t.sub(lh, rail_b + rail_t)
    glass_frame = t.join(
        t.box((stile, LT, lh), (t.add(cx, t.mul(sx, t.mul(sxx, -1.0))), 0.0, cz)),
        t.box((stile, LT, lh), (t.add(cx, t.mul(sx, sxx)), 0.0, cz)),
        t.box((t.sub(lw, 2 * stile), LT, rail_b), (cx, 0.0, FLOOR_GAP + rail_b / 2)),
        t.box((t.sub(lw, 2 * stile), LT, rail_t), (cx, 0.0, t.sub(t.add(FLOOR_GAP, lh), rail_t / 2))))
    pane = t.material(t.box((t.sub(lw, 2 * stile), t.mul(LT, 0.25), pane_h),
                            (cx, 0.0, t.add(FLOOR_GAP + rail_b, t.mul(pane_h, 0.5)))), MG)
    style = t.menu_index("Style", list(STYLES))
    body = t.material(t.pick(style, [flat, panels, glass_frame]), ML)
    glass_only = t.gswitch(t.is_index(style, 2), t.join(), pane)
    leaf = t.join(body, glass_only)
    # handles (on the side away from the hinge), on both faces
    hx = t.mul(sx, t.sub(lw, 0.12))
    handles = t.material(t.join(
        t.box((0.13, 0.02, 0.02), (hx, t.add(t.mul(LT, 0.5), 0.045), HH)),
        t.box((0.13, 0.02, 0.02), (hx, t.mul(t.add(t.mul(LT, 0.5), 0.045), -1.0), HH)),
        t.box((0.02, t.add(LT, 0.07), 0.02), (t.add(hx, t.mul(sx, 0.055)), 0.0, HH))), MH)
    leaf = t.join(leaf, handles)
    # turn around the hinge, then move the hinge into the frame on the opening side
    hinge_x = t.mul(t.mul(sx, -1.0), t.mul(lw, 0.5))
    hinge_y = t.mul(sy, t.sub(t.mul(T, 0.5), t.add(t.mul(LT, 0.5), 0.005)))
    leaf = t.move(leaf, (hinge_x, hinge_y, 0.0), rot_z=t.mul(OA, t.mul(sx, sy)))
    return t.output(t.join(frame, leaf))


def group():
    return gn.ensure_group(GROUP, build_group, BUILD)


def upgrade():
    """Rebuild an older door group in the open file (keeps every door's values)."""
    if bpy.data.node_groups.get(GROUP) is not None:
        group()


def _materials():
    util.material("MAT Door White", util.hex_color("#f3f1ec"), 0.45).use_fake_user = True
    util.material("MAT Door Handle", util.hex_color("#9a9a98"), 0.25).use_fake_user = True
    g = bpy.data.materials.get("MAT Door Glass")
    if g is None:
        g = util.material("MAT Door Glass", util.hex_color("#dfe9ee"), 0.05, alpha=0.3)
        b = util.principled(g)
        if b is not None and "Transmission Weight" in b.inputs:
            b.inputs["Transmission Weight"].default_value = 1.0
    g.use_fake_user = True


# --- styles --------------------------------------------------------------------------------

def _style(name):
    return KIND.style_values(name)


def _from_node(param, mod):
    return KIND.from_node(param, mod)


def _mod(o):
    return KIND.mod(o)


def _door(name):
    return KIND.get(name)


def _apply_style(o, d):
    KIND.apply_style(o, d)


def set_style(house_style=DEFAULT_STYLE, **params):
    """Change a door house style, e.g. set_style("Interior doors", style="Panels", panels=2).
    All doors using it change, except values a door has its own value for.

    params: style ('Flat', 'Panels', 'Glass'), panels, frame_width_cm, architrave_width_cm,
    architrave_thickness_cm, leaf_thickness_cm, handle_height_cm, frame_material,
    leaf_material, glass_material, handle_material.
    """
    n = KIND.set_style(house_style, **params)
    return util.report(house_style=house_style, kind="door", values=_style(house_style), parts=n, doors=n)


# --- placing doors ---------------------------------------------------------------------------

def _place(o, d, op):
    wall, _wd, a, direction, normal, c_off = walls.segment_frame(d["wall"], op["segment"])
    s = (op["offset_cm"] + op["width_cm"] / 2.0) * util.CM
    p = geom.add(geom.add(a, geom.mul(direction, s)), geom.mul(normal, c_off))
    o.location = (p[0], p[1], wall.matrix_world.translation.z)
    o.rotation_euler = (0.0, 0.0, math.atan2(direction[1], direction[0]))
    mod = _mod(o)
    gn.set_input(mod, "Width", op["width_cm"] * util.CM)
    gn.set_input(mod, "Height", op["height_cm"] * util.CM)
    gn.set_input(mod, "Wall Thickness", _wd["thickness_cm"] * util.CM)
    o.update_tag()


def add_door(wall, segment=None, offset_cm=None, width_cm=90.0, height_cm=210.0, opens_into=None, hinge="left",
             house_style=DEFAULT_STYLE, name=None, at_cm=None, **params):
    """Make a door opening in a wall and put a door in it.

    offset_cm: from the segment's first point to the near edge of the opening.
    at_cm: instead of segment and offset_cm, the centre of the door in plan cm (x, y).
    opens_into: the room the door swings into (default: the left side of the wall as drawn).
    hinge: 'left' or 'right', as seen standing in the room the door opens into.
    house_style: the house style to follow (default 'Interior doors'); extra params (see
    set_style) override it for this door only, e.g. style='Glass'.
    """
    for p in params:
        if p not in STYLE_PARAMS:
            raise HPError("Unknown door value '%s'. Known: %s" % (p, list(STYLE_PARAMS)))
    segment, offset_cm = walls.resolve_position(wall, segment, offset_cm, width_cm, at_cm)
    _materials()
    oid = walls.add_opening(wall, segment, offset_cm, width_cm, height_cm, 0.0, kind="door")["opening_id"]
    try:
        _w, _d, op = walls.find_opening(wall, oid)
        wobj, wd, a, direction, normal, c_off = walls.segment_frame(wall, segment)
        sy = 1
        if opens_into:
            s = (offset_cm + width_cm / 2.0) * util.CM
            centre = geom.add(geom.add(a, geom.mul(direction, s)), geom.mul(normal, c_off))
            poly = walls.room_polygon(opens_into)
            if geom.point_in_polygon(geom.add(centre, geom.mul(normal, 0.6)), poly):
                sy = 1
            elif geom.point_in_polygon(geom.add(centre, geom.mul(normal, -0.6)), poly):
                sy = -1
            else:
                raise HPError("The door is not on a wall of '%s'" % opens_into)
        if hinge not in ("left", "right"):
            raise HPError("hinge must be 'left' or 'right'")
        hinge_plus_x = (sy > 0) if hinge == "left" else (sy < 0)
        label = name or N.item_name("Door", opens_into or wobj.name)
        me = bpy.data.meshes.new(label)
        o = bpy.data.objects.new(util.unique_object_name(label), me)
        util.get_collection("Doors", util.top(N.HOUSE)).objects.link(o)
        mod = o.modifiers.new("HP Door", "NODES")
        mod.node_group = group()
        d = {"wall": wobj.name, "opening": oid, "style": house_style, "overrides": dict(params)}
        util.set_json(o, P_DOOR, d)
        o[N.P_KIND] = "door"
        if opens_into:
            o[N.P_ROOM] = opens_into
        gn.set_input(mod, "Hinge At +X", hinge_plus_x)
        gn.set_input(mod, "Opens To +Y", sy > 0)
        _apply_style(o, d)
        _place(o, d, op)
        o.lock_location = o.lock_rotation = o.lock_scale = (True, True, True)
    except Exception:
        walls.remove_opening(wall, oid)
        raise
    parts.changed()
    bpy.context.view_layer.update()
    return util.report(object=o.name, opening_id=oid, **door_info(o.name)["door"])


def set_part(name, width_cm=None, height_cm=None, offset_cm=None, open_angle_deg=None, flip_hinge=False,
             flip_swing=False, **params):
    """Change one door. Size and position change the wall opening too. Style values given here
    override the house style for this door only (reset_part removes the overrides)."""
    o, d = _door(name)
    mod = _mod(o)
    changes = {k: float(v) for k, v in (("width_cm", width_cm), ("height_cm", height_cm),
                                        ("offset_cm", offset_cm)) if v is not None}
    if changes:
        op = walls.update_opening(d["wall"], d["opening"], **changes)
        _place(o, d, op)
    if open_angle_deg is not None:
        gn.set_input(mod, "Open Angle", math.radians(max(0.0, min(180.0, open_angle_deg))))
    if flip_hinge:
        gn.set_input(mod, "Hinge At +X", not gn.get_input(mod, "Hinge At +X"))
    if flip_swing:
        gn.set_input(mod, "Opens To +Y", not gn.get_input(mod, "Opens To +Y"))
        gn.set_input(mod, "Hinge At +X", not gn.get_input(mod, "Hinge At +X"))  # same hinge as seen from the room
    if params:
        KIND.set_own(o, d, params)
    o.update_tag()
    parts.changed()
    bpy.context.view_layer.update()
    return door_info(o.name)


def reset_part(name):
    """Remove a door's own style values, so it follows its house style again."""
    return door_info(KIND.reset(name).name)


def door_info(name):
    o, d = _door(name)
    mod = _mod(o)
    _w, _wd, op = walls.find_opening(d["wall"], d["opening"])
    vals = {p: _from_node(p, mod) for p in STYLE_PARAMS}
    info = {"wall": d["wall"], "segment": op["segment"], "offset_cm": op["offset_cm"],
            "width_cm": op["width_cm"], "height_cm": op["height_cm"], "house_style": d["style"],
            "own_values": d.get("overrides", {}), "values": vals,
            "open_angle_deg": round(math.degrees(gn.get_input(mod, "Open Angle")), 1),
            "swing_radius_cm": round(_leaf_width(mod) * 100, 1)}
    return util.report(object=o.name, door=info)


def doors():
    return [door_info(o.name)["door"] | {"object": o.name}
            for o in bpy.data.objects if util.get_json(o, P_DOOR)]


def check(fix=None):
    """Find doors that no longer match their wall opening. See parts.check."""
    issues = check_issues(fix)
    if fix:
        bpy.context.view_layer.update()
    return util.report(issues=issues)


def check_issues(fix=None):
    issues = []
    for o in bpy.data.objects:
        d = util.get_json(o, P_DOOR)
        if not d:
            continue
        try:
            wobj, wd, op = walls.find_opening(d["wall"], d["opening"])
        except HPError as e:
            issues.append({"object": o.name, "problem": str(e)})
            continue
        mod = _mod(o)
        w = gn.get_input(mod, "Width") * 100
        h = gn.get_input(mod, "Height") * 100
        t = gn.get_input(mod, "Wall Thickness") * 100
        diff = {}
        if abs(w - op["width_cm"]) > 0.05:
            diff["width_cm"] = [round(w, 1), op["width_cm"]]
        if abs(h - op["height_cm"]) > 0.05:
            diff["height_cm"] = [round(h, 1), op["height_cm"]]
        if abs(t - wd["thickness_cm"]) > 0.05:
            diff["wall_thickness_cm"] = [round(t, 1), wd["thickness_cm"]]
        if not diff:
            continue
        issue = {"object": o.name, "door_vs_opening": diff}
        if fix == "door" and ("width_cm" in diff or "height_cm" in diff):
            op = walls.update_opening(d["wall"], d["opening"], width_cm=round(w, 2), height_cm=round(h, 2))
            issue["fixed"] = "opening resized to the door"
        if fix in ("wall", "door"):
            _place(o, d, op)
            issue.setdefault("fixed", "door follows the opening")
        issues.append(issue)
    return issues


info = door_info


# --- swing area for collision checks ----------------------------------------------------------

def _leaf_width(mod):
    return gn.get_input(mod, "Width") - 2 * gn.get_input(mod, "Frame Width") - 2 * LEAF_GAP


def swing_areas():
    """Floor area each door sweeps when it opens 90 degrees: (polygon, z0, z1, door name)."""
    out = []
    for o in bpy.data.objects:
        if not util.get_json(o, P_DOOR) or not o.visible_get():
            continue
        mod = _mod(o)
        r = _leaf_width(mod)
        sx = -1.0 if gn.get_input(mod, "Hinge At +X") else 1.0
        sy = 1.0 if gn.get_input(mod, "Opens To +Y") else -1.0
        t = gn.get_input(mod, "Wall Thickness")
        hinge = Vector((-sx * r / 2.0, sy * t / 2.0, 0.0))
        pts = [hinge]
        for k in range(7):
            a = math.radians(90.0 * k / 6.0)
            pts.append(hinge + Vector((sx * r * math.cos(a), sy * r * math.sin(a), 0.0)))
        mw = o.matrix_world
        poly = [tuple((mw @ p)[:2]) for p in pts]
        out.append((poly, mw.translation.z, mw.translation.z + gn.get_input(mod, "Height"), o.name))
    return out


KIND.module = __import__("sys").modules[__name__]
