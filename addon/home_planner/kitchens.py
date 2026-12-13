# SPDX-License-Identifier: GPL-3.0-or-later
"""Kitchens: a run of Geometry Nodes cabinets ('HP Cabinet v1') along a wall, with wall
cabinets above and a worktop ('HP Worktop v1') on top.

Who decides what:
- WHERE and WHAT: Python. A kitchen run is a list of modules (width, type such as Doors,
  Drawers, Sink, Oven, Dishwasher or Open, and the number of doors or drawers) placed side by
  side along one wall segment, on the room's side. The run, its sizes and its modules are
  stored on the scene ('hp_kitchens'); changing a module's width moves the others.
- HOW IT LOOKS: the cabinets' house style (default 'Kitchen': front style, handles,
  materials, plinth height) and the worktop's house style (default 'Worktop').

Every cabinet's origin is at the back centre of its bottom, against the wall; local +Y
points into the room.
"""

import math

import bpy

from . import geom, gn, parts, util, walls
from . import naming as N
from .util import HPError

CABINET_GROUP = "HP Cabinet v1"
WORKTOP_GROUP = "HP Worktop v1"
CABINET_MOD = "HP Cabinet"
WORKTOP_MOD = "HP Worktop"
P_CABINET = "hp_cabinet"        # JSON: run, row ('base' or 'wall'), index, style, overrides
P_WORKTOP = "hp_worktop"        # JSON: run, style, overrides
P_KITCHENS = "hp_kitchens"      # scene JSON: {run name: run definition}
TYPES = ("Doors", "Drawers", "Sink", "Oven", "Dishwasher", "Open")
WALL_TYPES = ("Doors", "Open")
FRONT_STYLES = ("Flat", "Shaker")
HANDLES = ("Bar", "Knob", "None")
STANDARD_WIDTHS = (20, 30, 40, 60, 80)
CT = 0.018          # carcass board
FT = 0.019          # front thickness
GAP = 0.003         # between fronts

CABINET_PARAMS = {
    "front_style": ("Front Style", "menu"),
    "handle": ("Handle", "menu"),
    "plinth_cm": ("Plinth", 0.01),
    "front_material": ("Front Material", "material"),
    "carcass_material": ("Carcass Material", "material"),
    "handle_material": ("Handle Material", "material"),
    "plinth_material": ("Plinth Material", "material"),
    "steel_material": ("Steel Material", "material"),
    "glass_material": ("Glass Material", "material"),
}
CABINET_DEFAULTS = {"front_style": "Flat", "handle": "Bar", "plinth_cm": 8.0,
                    "front_material": "MAT Kitchen Front White", "carcass_material": "MAT Kitchen Carcass",
                    "handle_material": "MAT Kitchen Steel", "plinth_material": "MAT Kitchen Front White",
                    "steel_material": "MAT Kitchen Steel", "glass_material": "MAT Kitchen Oven Glass"}
WORKTOP_PARAMS = {
    "thickness_cm": ("Thickness", 0.01),
    "overhang_cm": ("Overhang", 0.01),
    "material": ("Material", "material"),
}
WORKTOP_DEFAULTS = {"thickness_cm": 3.8, "overhang_cm": 2.0, "material": "MAT Worktop Oak"}

CABINET = parts.Kind("cabinet", "Cabinet", CABINET_GROUP, CABINET_MOD, P_CABINET, "hp_cabinet_styles", "Kitchen",
                     CABINET_PARAMS, CABINET_DEFAULTS, menus={"front_style": FRONT_STYLES, "handle": HANDLES},
                     words=("kitchen", "cabinet"))
WORKTOP = parts.Kind("worktop", "Worktop", WORKTOP_GROUP, WORKTOP_MOD, P_WORKTOP, "hp_worktop_styles", "Worktop",
                     WORKTOP_PARAMS, WORKTOP_DEFAULTS, words=("worktop", "benchtop", "countertop"))


# --- node groups -----------------------------------------------------------------------------

FRONT_GROUP = "HP Cabinet Front v1"


def build_front_group():
    """One front (door or drawer) with its Shaker frame and handle, used once per front by
    'HP Cabinet v1'. A group of its own keeps the cabinet group small and quick to build."""
    t = gn.Tree(FRONT_GROUP)
    xc = t.input("X", "NodeSocketFloat", 0.0, subtype="DISTANCE")
    zc = t.input("Z", "NodeSocketFloat", 0.4, subtype="DISTANCE")
    fw = t.input("Width", "NodeSocketFloat", 0.6, subtype="DISTANCE")
    fh = t.input("Height", "NodeSocketFloat", 0.8, subtype="DISTANCE")
    Dc = t.input("Carcass Depth", "NodeSocketFloat", 0.58, subtype="DISTANCE")
    WC = t.input("Wall Cabinet", "NodeSocketBool", False)
    shaker = t.input("Shaker", "NodeSocketBool", False)
    handle = t.input("Handle", "NodeSocketInt", 0)
    MF = t.input("Front Material", "NodeSocketMaterial")
    MH = t.input("Handle Material", "NodeSocketMaterial")
    y_face = t.add(Dc, FT)
    panel = t.box((fw, FT, fh), (xc, t.add(Dc, FT / 2), zc))
    s = 0.06
    y = t.add(y_face, 0.003)
    half_w = t.sub(t.mul(fw, 0.5), s / 2)
    half_h = t.sub(t.mul(fh, 0.5), s / 2)
    frame = t.join(
        t.box((s, 0.006, fh), (t.sub(xc, half_w), y, zc)),
        t.box((s, 0.006, fh), (t.add(xc, half_w), y, zc)),
        t.box((t.sub(fw, 2 * s), 0.006, s), (xc, y, t.add(zc, half_h))),
        t.box((t.sub(fw, 2 * s), 0.006, s), (xc, y, t.sub(zc, half_h))))
    panel = t.material(t.join(panel, t.gswitch(shaker, t.join(), frame)), MF)
    # the handle sits near the top edge (base cabinets) or the bottom edge (wall cabinets)
    zh = t.fswitch(WC, t.sub(t.add(zc, t.mul(fh, 0.5)), 0.04), t.add(t.sub(zc, t.mul(fh, 0.5)), 0.04))
    yb = t.add(y_face, t.fswitch(shaker, 0.0, 0.006))
    bl = t.math("MINIMUM", 0.3, t.mul(fw, 0.6))
    post = t.sub(t.mul(bl, 0.5), 0.015)
    bar = t.join(
        t.box((bl, 0.012, 0.012), (xc, t.add(yb, 0.02), zh)),
        t.box((0.01, 0.014, 0.01), (t.sub(xc, post), t.add(yb, 0.007), zh)),
        t.box((0.01, 0.014, 0.01), (t.add(xc, post), t.add(yb, 0.007), zh)))
    knob = t.box((0.025, 0.025, 0.025), (xc, t.add(yb, 0.0125), zh))
    h = t.material(t.pick(handle, [bar, knob, t.join()]), MH)
    return t.output(t.join(panel, h))


def build_cabinet_group():
    t = gn.Tree(CABINET_GROUP)
    W = t.input("Width", "NodeSocketFloat", 0.6, 0.1, 1.5, "DISTANCE")
    D = t.input("Depth", "NodeSocketFloat", 0.6, 0.15, 1.0, "DISTANCE")
    H = t.input("Height", "NodeSocketFloat", 0.8, 0.2, 2.5, "DISTANCE", "Carcass height")
    t.input("Type", "NodeSocketMenu")
    ND = t.input("Doors", "NodeSocketInt", 2, 1, 2)
    NR = t.input("Drawers", "NodeSocketInt", 3, 1, 4)
    WC = t.input("Wall Cabinet", "NodeSocketBool", False)
    TE = t.input("Top Extra", "NodeSocketFloat", 0.038, 0.0, 0.1, "DISTANCE", "Worktop thickness, for the sink")
    t.input("Front Style", "NodeSocketMenu")
    t.input("Handle", "NodeSocketMenu")
    PL = t.input("Plinth", "NodeSocketFloat", 0.08, 0.0, 0.3, "DISTANCE")
    MF = t.input("Front Material", "NodeSocketMaterial")
    MC = t.input("Carcass Material", "NodeSocketMaterial")
    MH = t.input("Handle Material", "NodeSocketMaterial")
    MP = t.input("Plinth Material", "NodeSocketMaterial")
    MS = t.input("Steel Material", "NodeSocketMaterial")
    MG = t.input("Glass Material", "NodeSocketMaterial")

    P = t.fswitch(WC, PL, 0.0)                    # wall cabinets hang: no plinth
    Dc = t.sub(D, FT)
    top = t.add(P, H)
    # carcass: two sides, bottom, top and back
    side_x = t.sub(t.mul(W, 0.5), CT / 2)
    inner_w = t.sub(W, 2 * CT)
    carcass = t.join(
        t.box((CT, Dc, H), (t.mul(side_x, -1.0), t.mul(Dc, 0.5), t.add(P, t.mul(H, 0.5)))),
        t.box((CT, Dc, H), (side_x, t.mul(Dc, 0.5), t.add(P, t.mul(H, 0.5)))),
        t.box((inner_w, Dc, CT), (0.0, t.mul(Dc, 0.5), t.add(P, CT / 2))),
        t.box((inner_w, Dc, CT), (0.0, t.mul(Dc, 0.5), t.sub(top, CT / 2))),
        t.box((inner_w, 0.008, t.sub(H, 2 * CT)), (0.0, 0.004, t.add(P, t.mul(H, 0.5)))))
    carcass = t.material(carcass, MC)
    plinth = t.material(t.box((W, 0.016, t.math("MAXIMUM", P, 0.001)),
                              (0.0, t.sub(Dc, 0.05), t.mul(P, 0.5))), MP)
    plinth = t.gswitch(t.math("GREATER_THAN", P, 0.005), t.join(), plinth)

    style = t.menu_index("Front Style", list(FRONT_STYLES))
    handle = t.menu_index("Handle", list(HANDLES))
    shaker = t.is_index(style, 1)
    y_face = t.add(Dc, FT)                        # the front face of a front
    front_group = build_front_group()

    def front(xc, zc, fw, fh):
        return t.call(front_group, X=xc, Z=zc, Width=fw, Height=fh, Carcass_Depth=Dc, Wall_Cabinet=WC,
                      Shaker=shaker, Handle=handle, Front_Material=MF, Handle_Material=MH)

    def across(n):
        fw = t.sub(t.div(W, float(n)), GAP)
        zc = t.add(P, t.mul(H, 0.5))
        return t.join(*[front(t.add(t.mul(W, -0.5), t.mul(W, (k + 0.5) / n)), zc, fw, t.sub(H, GAP))
                        for k in range(n)])

    def stacked(m):
        fh = t.sub(t.div(H, float(m)), GAP)
        return t.join(*[front(0.0, t.add(P, t.mul(H, (j + 0.5) / m)), t.sub(W, GAP), fh) for j in range(m)])

    doors = t.pick(t.sub(ND, 1.0), [across(1), across(2)])
    drawers = [stacked(m) for m in range(1, 5)]
    drawer_geo = t.pick(t.sub(NR, 1.0), drawers)
    # sink: a steel bowl rim on the worktop and a tap behind it
    zt = t.add(top, TE)
    sink_top = t.material(t.join(
        t.box((t.sub(W, 0.12), t.sub(Dc, 0.2), 0.004), (0.0, t.add(t.mul(Dc, 0.5), 0.03), t.add(zt, 0.002))),
        t.box((0.03, 0.03, 0.25), (0.0, 0.07, t.add(zt, 0.125))),
        t.box((0.03, 0.15, 0.03), (0.0, 0.07 + 0.015 + 0.075, t.add(zt, 0.235)))), MS)
    # oven: a steel control strip and a dark glass door, with a drawer below when there is room
    oh = t.math("MINIMUM", H, 0.6)
    below = t.sub(H, oh)
    oven = t.join(
        t.material(t.box((t.sub(W, GAP), FT, 0.08), (0.0, t.add(Dc, FT / 2), t.sub(top, 0.04 + GAP / 2))), MS),
        t.material(t.box((t.sub(W, GAP), FT, t.sub(oh, 0.08 + GAP)),
                         (0.0, t.add(Dc, FT / 2), t.sub(t.sub(top, 0.08), t.mul(t.sub(oh, 0.08), 0.5)))), MG),
        t.material(t.box((t.mul(W, 0.7), 0.015, 0.015), (0.0, t.add(y_face, 0.03), t.sub(top, 0.12))), MS))
    low_drawer = front(0.0, t.add(P, t.mul(below, 0.5)), t.sub(W, GAP), t.math("MAXIMUM", t.sub(below, GAP), 0.01))
    oven = t.join(oven, t.gswitch(t.math("GREATER_THAN", below, 0.08), t.join(), low_drawer))
    shelf = t.material(t.box((inner_w, t.sub(Dc, 0.008), CT), (0.0, t.add(0.008, t.mul(t.sub(Dc, 0.008), 0.5)),
                                                                 t.add(P, t.mul(H, 0.5)))), MC)
    kind = t.menu_index("Type", list(TYPES))
    fronts = t.pick(kind, [doors, drawer_geo, t.join(doors, sink_top), oven, drawers[0], shelf])
    return t.output(t.join(carcass, plinth, fronts))


def build_worktop_group():
    t = gn.Tree(WORKTOP_GROUP)
    L = t.input("Length", "NodeSocketFloat", 2.4, 0.1, 10.0, "DISTANCE")
    D = t.input("Depth", "NodeSocketFloat", 0.6, 0.2, 1.5, "DISTANCE", "Depth of the cabinets below")
    T = t.input("Thickness", "NodeSocketFloat", 0.038, 0.005, 0.1, "DISTANCE")
    OH = t.input("Overhang", "NodeSocketFloat", 0.02, 0.0, 0.1, "DISTANCE", "In front of the fronts")
    M = t.input("Material", "NodeSocketMaterial")
    depth = t.add(D, OH)
    return t.output(t.material(t.box((L, depth, T), (0.0, t.mul(depth, 0.5), t.mul(T, 0.5))), M))


def _group(name, builder):
    ng = bpy.data.node_groups.get(name)
    return ng if ng is not None else builder()


def _materials():
    for name, color, rough in (("MAT Kitchen Front White", "#f1efea", 0.35), ("MAT Kitchen Carcass", "#e6e3dc", 0.6),
                               ("MAT Kitchen Steel", "#a7a9aa", 0.25), ("MAT Kitchen Oven Glass", "#1c1d1f", 0.08),
                               ("MAT Worktop Oak", "#b58a5a", 0.45)):
        m = util.material(name, util.hex_color(color), rough)
        m.use_fake_user = True
        if "Steel" in name:
            b = util.principled(m)
            if b is not None and "Metallic" in b.inputs:
                b.inputs["Metallic"].default_value = 1.0


# --- runs ------------------------------------------------------------------------------------

def _runs():
    return util.get_json(bpy.context.scene, P_KITCHENS, {}) or {}


def _save_runs(reg):
    util.set_json(bpy.context.scene, P_KITCHENS, reg)


def _module(item, row):
    """A module from 60, (60, 'Drawers'), (60, 'Drawers', 4) or {'width_cm': 60, 'type': ...}."""
    if isinstance(item, dict):
        m = dict(item)
    elif isinstance(item, (list, tuple)):
        m = {"width_cm": item[0]}
        if len(item) > 1:
            m["type"] = item[1]
        if len(item) > 2:
            m["count"] = item[2]
    else:
        m = {"width_cm": item}
    try:
        m["width_cm"] = float(m["width_cm"])
    except (KeyError, TypeError, ValueError):
        raise HPError("A module needs a width in cm, e.g. 60 or (60, 'Drawers')") from None
    if not 10 <= m["width_cm"] <= 150:
        raise HPError("Module width %g cm: use 10-150 cm (standard: %s)" % (m["width_cm"], list(STANDARD_WIDTHS)))
    m["type"] = str(m.get("type", "Doors")).capitalize()
    allowed = TYPES if row == "base" else WALL_TYPES
    if m["type"] not in allowed:
        raise HPError("Module type '%s': use one of %s" % (m["type"], list(allowed)))
    default = (1 if m["width_cm"] <= 45 else 2) if m["type"] in ("Doors", "Sink") else 3
    m["count"] = int(m.get("count", default))
    limit = 2 if m["type"] in ("Doors", "Sink") else 4
    if not 1 <= m["count"] <= limit:
        raise HPError("A %s module has 1-%d %s" % (m["type"], limit, "doors" if limit == 2 else "drawers"))
    return {"width_cm": m["width_cm"], "type": m["type"], "count": m["count"]}


def _frame(run):
    """Start point on the wall face, direction along the run, and the rotation of the parts."""
    wobj, wd, a, direction, normal, c_off = walls.segment_frame(run["wall"], run["segment"])
    side = run["side"]
    face = geom.add(a, geom.mul(normal, c_off + side * wd["thickness_cm"] * util.CM / 2.0))
    rot = math.atan2(direction[1], direction[0]) + (0.0 if side > 0 else math.pi)
    return wobj, face, direction, rot


def _seg_length(run):
    wobj, wd, a, direction, normal, c_off = walls.segment_frame(run["wall"], run["segment"])
    pts = wd["points_cm"]
    i = run["segment"]
    b = pts[(i + 1) % len(pts)]
    return math.dist(pts[i], b)


def _check_fits(run):
    for row, key, start in (("base", "modules", run["offset_cm"]), ("wall", "wall_modules", run["wall_offset_cm"])):
        total = sum(m["width_cm"] for m in run[key])
        if start < -1e-6 or start + total > _seg_length(run) + 1e-6:
            raise HPError("The %s cabinets (%g cm from %g cm) do not fit the wall segment (%g cm long)"
                          % (row, total, start, _seg_length(run)))


def _parts_of(name):
    cabs = sorted((o for o in CABINET.objects() if util.get_json(o, P_CABINET)["run"] == name),
                  key=lambda o: (util.get_json(o, P_CABINET)["row"], util.get_json(o, P_CABINET)["index"]))
    top = next((o for o in WORKTOP.objects() if util.get_json(o, P_WORKTOP)["run"] == name), None)
    return cabs, top


def _new_object(label, kind, mod_name, group, prop, data, room):
    o = bpy.data.objects.new(util.unique_object_name(label), bpy.data.meshes.new(label))
    util.get_collection("Kitchen", util.top(N.HOUSE)).objects.link(o)
    mod = o.modifiers.new(mod_name, "NODES")
    mod.node_group = group
    util.set_json(o, prop, data)
    o[N.P_KIND] = kind
    if room:
        o[N.P_ROOM] = room
    o.lock_location = o.lock_rotation = o.lock_scale = (True, True, True)
    return o


def _sync_objects(name):
    """Make the run's cabinet objects match its modules (add or remove at the end of a row)."""
    run = _runs()[name]
    cabs, top = _parts_of(name)
    for row, key in (("base", "modules"), ("wall", "wall_modules")):
        have = [o for o in cabs if util.get_json(o, P_CABINET)["row"] == row]
        for o in have[len(run[key]):]:
            bpy.data.objects.remove(o)
        for k in range(len(have), len(run[key])):
            label = N.item_name("Cabinet" if row == "base" else "Wall cabinet", run["room"] or name)
            o = _new_object(label, "cabinet", CABINET_MOD, _group(CABINET_GROUP, build_cabinet_group), P_CABINET,
                            {"run": name, "row": row, "index": k, "style": run["style"], "overrides": {}},
                            run["room"])
            CABINET.apply_style(o, util.get_json(o, P_CABINET))
    if run["worktop"] and top is None:
        o = _new_object(N.item_name("Worktop", run["room"] or name), "worktop", WORKTOP_MOD,
                        _group(WORKTOP_GROUP, build_worktop_group), P_WORKTOP,
                        {"run": name, "style": run["worktop_style"], "overrides": {}}, run["room"])
        WORKTOP.apply_style(o, util.get_json(o, P_WORKTOP))
    elif not run["worktop"] and top is not None:
        bpy.data.objects.remove(top)


def _layout(name):
    """Place every part of a run from its definition."""
    run = _runs()[name]
    _sync_objects(name)
    cabs, top = _parts_of(name)
    wobj, face, direction, rot = _frame(run)
    z0 = wobj.matrix_world.translation.z
    te = WORKTOP.from_node("thickness_cm", WORKTOP.mod(top)) * util.CM if top is not None else 0.0
    plinth = 0.0
    for o in cabs:
        c = util.get_json(o, P_CABINET)
        row = c["row"]
        mods = run["modules" if row == "base" else "wall_modules"]
        m = mods[c["index"]]
        start = run["offset_cm" if row == "base" else "wall_offset_cm"]
        s = (start + sum(x["width_cm"] for x in mods[:c["index"]]) + m["width_cm"] / 2.0) * util.CM
        p = geom.add(face, geom.mul(direction, s))
        z = z0 + (run["wall_bottom_cm"] * util.CM if row == "wall" else 0.0)
        o.location = (p[0], p[1], z)
        o.rotation_euler = (0.0, 0.0, rot)
        mod = CABINET.mod(o)
        gn.set_input(mod, "Width", m["width_cm"] * util.CM)
        gn.set_input(mod, "Depth", run["base_depth_cm" if row == "base" else "wall_depth_cm"] * util.CM)
        gn.set_input(mod, "Height", run["base_height_cm" if row == "base" else "wall_height_cm"] * util.CM)
        gn.set_input(mod, "Type", m["type"])
        gn.set_input(mod, "Doors", min(m["count"], 2))
        gn.set_input(mod, "Drawers", m["count"])
        gn.set_input(mod, "Wall Cabinet", row == "wall")
        gn.set_input(mod, "Top Extra", te)
        if row == "base":
            plinth = gn.get_input(mod, "Plinth")
        o.update_tag()
    if top is not None:
        total = sum(m["width_cm"] for m in run["modules"])
        p = geom.add(face, geom.mul(direction, (run["offset_cm"] + total / 2.0) * util.CM))
        top.location = (p[0], p[1], z0 + plinth + run["base_height_cm"] * util.CM)
        top.rotation_euler = (0.0, 0.0, rot)
        mod = WORKTOP.mod(top)
        gn.set_input(mod, "Length", total * util.CM)
        gn.set_input(mod, "Depth", run["base_depth_cm"] * util.CM)
        top.update_tag()


def refresh_all():
    for name in list(_runs()):
        try:
            _layout(name)
        except HPError:
            pass        # the wall is gone: check() reports it


parts.ON_CHANGE["kitchen"] = refresh_all


def _room_side(wall, segment, offset_cm, length_cm, room):
    _o, wd, a, direction, normal, c_off = walls.segment_frame(wall, segment)
    centre = geom.add(geom.add(a, geom.mul(direction, (offset_cm + length_cm / 2.0) * util.CM)),
                      geom.mul(normal, c_off))
    reach = wd["thickness_cm"] * util.CM / 2.0 + 0.3
    found = []
    for r in ([room] if room else [x["room"] for x in walls.rooms()]):
        poly = walls.room_polygon(r)
        if geom.point_in_polygon(geom.add(centre, geom.mul(normal, reach)), poly):
            found.append((1, r))
        elif geom.point_in_polygon(geom.add(centre, geom.mul(normal, -reach)), poly):
            found.append((-1, r))
    if len(found) == 1:
        return found[0]
    if room:
        raise HPError("The kitchen is not on a wall of '%s'" % room)
    if found:
        raise HPError("This wall has a room on both sides (%s): pass room=" % " and ".join(r for _s, r in found))
    raise HPError("No room on either side of this wall: add_room first, or pass room=")


# --- commands --------------------------------------------------------------------------------

def add_kitchen(wall, segment, offset_cm, modules, wall_modules=None, room=None, worktop=True,
                wall_offset_cm=None, base_height_cm=80.0, base_depth_cm=60.0, wall_bottom_cm=150.0,
                wall_height_cm=80.0, wall_depth_cm=37.0, house_style="Kitchen", worktop_style="Worktop", name=None):
    """Put a kitchen run along one wall segment: base cabinets side by side, an optional row
    of wall cabinets and a worktop.

    modules: base cabinets from offset_cm along the segment, e.g.
      [(60, "Drawers"), (60, "Sink"), (60, "Dishwasher"), 60, (40, "Doors", 1)]
      A plain number is a cabinet with doors. Types: Doors, Drawers, Sink, Oven, Dishwasher,
      Open; the third value is the number of doors (1-2) or drawers (1-4).
      Standard widths (IKEA METOD and most makers): 20, 30, 40, 60, 80 cm.
    wall_modules: wall cabinets (types Doors or Open), from wall_offset_cm (default: the same
      start as the base row). wall_bottom_cm: floor to their underside (default 150).
    room: the room the kitchen stands in (found by itself when there is one on either side).
    Sizes in cm: base 80 high (plus the plinth from the house style) and 60 deep, wall
    cabinets 80 high and 37 deep.
    """
    CABINET.validate({})
    base = [_module(m, "base") for m in modules]
    if not base:
        raise HPError("A kitchen needs at least one base module")
    upper = [_module(m, "wall") for m in (wall_modules or [])]
    length = sum(m["width_cm"] for m in base)
    side, room = _room_side(wall, segment, offset_cm, length, room)
    label = name or N.item_name("Kitchen", room)
    reg = _runs()
    if label in reg:
        label = N.unique(label, set(reg))
    run = {"wall": util.obj(wall).name, "segment": int(segment), "side": side, "room": room,
           "offset_cm": float(offset_cm), "modules": base, "wall_modules": upper,
           "wall_offset_cm": float(offset_cm if wall_offset_cm is None else wall_offset_cm),
           "base_height_cm": float(base_height_cm), "base_depth_cm": float(base_depth_cm),
           "wall_bottom_cm": float(wall_bottom_cm), "wall_height_cm": float(wall_height_cm),
           "wall_depth_cm": float(wall_depth_cm), "worktop": bool(worktop), "style": house_style,
           "worktop_style": worktop_style}
    _check_fits(run)
    _materials()
    reg[label] = run
    _save_runs(reg)
    try:
        _layout(label)
    except Exception:
        remove_kitchen(label)
        raise
    bpy.context.view_layer.update()
    return kitchen_info(label)


def _run_name(name):
    reg = _runs()
    if name in reg:
        return name
    o = bpy.data.objects.get(name)
    d = (util.get_json(o, P_CABINET) or util.get_json(o, P_WORKTOP)) if o is not None else None
    if d and d.get("run") in reg:
        return d["run"]
    raise HPError("No kitchen '%s'. Kitchens: %s" % (name, list(reg)))


def remove_kitchen(name):
    """Remove a kitchen run and all its cabinets and worktop."""
    run_name = _run_name(name) if name not in _runs() else name
    cabs, top = _parts_of(run_name)
    for o in cabs + ([top] if top else []):
        bpy.data.objects.remove(o)
    reg = _runs()
    reg.pop(run_name, None)
    _save_runs(reg)
    return util.report(removed=run_name)


def _warnings(name):
    """Cabinets in front of windows or doors, or in a door's swing."""
    from . import doors
    run = _runs()[name]
    out = []
    wobj = util.obj(run["wall"])
    ops = [op for op in util.get_json(wobj, N.P_WALL)["openings"] if op["segment"] == run["segment"]]
    rows = (("base", "modules", run["offset_cm"], 0.0, run["base_height_cm"] + 15.0),
            ("wall", "wall_modules", run["wall_offset_cm"], run["wall_bottom_cm"],
             run["wall_bottom_cm"] + run["wall_height_cm"]))
    for row, key, start, z0, z1 in rows:
        u = start
        for k, m in enumerate(run[key]):
            u0, u1 = u, u + m["width_cm"]
            u = u1
            for op in ops:
                lo, hi = op.get("sill_cm", 0.0), op.get("sill_cm", 0.0) + op["height_cm"]
                if op["offset_cm"] < u1 and op["offset_cm"] + op["width_cm"] > u0 and lo < z1 and hi > z0:
                    out.append("%s cabinet %d (%g-%g cm) covers a %s opening (%g-%g cm, sill %g cm)"
                               % (row.capitalize(), k + 1, u0, u1, op.get("kind", "wall"), op["offset_cm"],
                                  op["offset_cm"] + op["width_cm"], lo))
    for quad, za, zb, cname in fixtures(name):
        for poly, _z0, _z1, dname in doors.swing_areas():
            if za < 0.3 and geom.convex_overlap_depth(quad, poly) > 0.01:
                out.append("%s is in the swing of %s" % (cname, dname))
    return out


def kitchen_info(name):
    """A kitchen run: its modules (with the object of each), lengths and warnings."""
    run_name = _run_name(name)
    run = _runs()[run_name]
    cabs, top = _parts_of(run_name)
    objs = {(util.get_json(o, P_CABINET)["row"], util.get_json(o, P_CABINET)["index"]): o.name for o in cabs}
    info = dict(run)
    info["modules"] = [dict(m, object=objs.get(("base", k))) for k, m in enumerate(run["modules"])]
    info["wall_modules"] = [dict(m, object=objs.get(("wall", k))) for k, m in enumerate(run["wall_modules"])]
    info["length_cm"] = sum(m["width_cm"] for m in run["modules"])
    info["worktop_object"] = top.name if top else None
    if cabs:
        v = {p: CABINET.from_node(p, CABINET.mod(cabs[0])) for p in CABINET_PARAMS}
        info["look"] = v
        info["worktop_height_cm"] = round(run["base_height_cm"] + v["plinth_cm"] +
                                          (WORKTOP.from_node("thickness_cm", WORKTOP.mod(top)) if top else 0.0), 1)
    info["warnings"] = _warnings(run_name)
    return util.report(kitchen=run_name, **info)


def kitchens():
    return [kitchen_info(n) for n in _runs()]


def fixtures(name=None):
    """Footprints of kitchen parts for collision checks: (quad, z0, z1, object name)."""
    out = []
    for nm, run in _runs().items():
        if name and nm != name:
            continue
        cabs, top = _parts_of(nm)
        for o in cabs:
            if not o.visible_get():
                continue
            c = util.get_json(o, P_CABINET)
            row = c["row"]
            m = run["modules" if row == "base" else "wall_modules"][c["index"]]
            w = m["width_cm"] * util.CM
            d = run["base_depth_cm" if row == "base" else "wall_depth_cm"] * util.CM
            h = run["base_height_cm" if row == "base" else "wall_height_cm"] * util.CM
            if row == "base":
                h += gn.get_input(CABINET.mod(o), "Plinth")
            out.append(_box(o, w, d, h))
        if top is not None and top.visible_get():
            mod = WORKTOP.mod(top)
            out.append(_box(top, gn.get_input(mod, "Length"), gn.get_input(mod, "Depth") + gn.get_input(mod, "Overhang"),
                            gn.get_input(mod, "Thickness")))
    return out


def _box(o, w, d, h):
    mw = o.matrix_world
    from mathutils import Vector
    quad = [tuple((mw @ Vector((x, y, 0.0)))[:2]) for x, y in ((-w / 2, 0.0), (w / 2, 0.0), (w / 2, d), (-w / 2, d))]
    z = mw.translation.z
    return quad, z, z + h, o.name


# --- one part --------------------------------------------------------------------------------

def _kind_of(o):
    return CABINET if util.get_json(o, P_CABINET) else WORKTOP


def set_part(name, width_cm=None, type=None, count=None, **params):  # noqa: A002  (the AI's word)
    """Change one cabinet: width_cm, type and count change the run (the cabinets after it
    move along); look values (see set_style) are this cabinet's own. For a worktop: its
    look values (thickness_cm, overhang_cm, material)."""
    o = util.obj(name)
    kind = _kind_of(o)
    o, d = kind.get(name)
    if kind is CABINET and (width_cm is not None or type is not None or count is not None):
        reg = _runs()
        run = reg[d["run"]]
        key = "modules" if d["row"] == "base" else "wall_modules"
        m = dict(run[key][d["index"]])
        if width_cm is not None:
            m["width_cm"] = width_cm
        if type is not None:
            m["type"] = type
            if count is None:
                m.pop("count", None)
        if count is not None:
            m["count"] = count
        run[key][d["index"]] = _module(m, d["row"])
        _check_fits(run)
        _save_runs(reg)
    elif kind is WORKTOP and (width_cm is not None or type is not None or count is not None):
        raise HPError("A worktop follows its cabinets: change the cabinets instead")
    if params:
        kind.set_own(o, d, params)
    _layout(d["run"])
    bpy.context.view_layer.update()
    return info(o.name)


def reset_part(name):
    """Remove a cabinet's or worktop's own look values."""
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
    out = {"kitchen": d["run"], "house_style": d["style"], "own_values": d.get("overrides", {}),
           "values": {p: kind.from_node(p, kind.mod(o)) for p in kind.params}}
    if kind is CABINET and run:
        out.update(row=d["row"], index=d["index"],
                   **run["modules" if d["row"] == "base" else "wall_modules"][d["index"]])
    return util.report(object=o.name, **{kind.kind: out})


cabinet_info = info


def check_issues(fix=None):
    issues = []
    for nm, run in _runs().items():
        try:
            walls.segment_frame(run["wall"], run["segment"])
        except HPError as e:
            issues.append({"kitchen": nm, "problem": str(e)})
            continue
        if fix:
            _layout(nm)
    return issues


class _Module:
    """The interface parts.py calls (set_part, reset_part, info, check_issues)."""
    set_part = staticmethod(set_part)
    reset_part = staticmethod(reset_part)
    info = staticmethod(info)

    @staticmethod
    def check_issues(fix=None):
        return check_issues(fix)


CABINET.module = _Module
WORKTOP.module = type("_WorktopModule", (), {"set_part": staticmethod(set_part),
                                             "reset_part": staticmethod(reset_part), "info": staticmethod(info),
                                             "check_issues": staticmethod(lambda fix=None: [])})
