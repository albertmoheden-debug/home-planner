# SPDX-License-Identifier: GPL-3.0-or-later
"""Windows: a Geometry Nodes window ('HP Window v1') placed in a wall opening with a sill.

Who decides what (the same as doors):
- WHERE: the wall's opening (walls.py) is the truth for position, width, height and the
  sill height. Commands keep the window and the hole in step; check() finds drift.
- HOW IT LOOKS: the node group's inputs (casements, glazing bars, frame, window board,
  materials). A house style (default 'Windows') holds shared values; a window can
  override some.

The object's origin is at the bottom centre of the opening. Local +Y points into the room
(inside), -Y outside. Casements open outwards, as Swedish windows do.
"""

import math

import bpy

from . import geom, gn, parts, util, walls
from . import naming as N
from .util import HPError

GROUP = "HP Window v1"
MODIFIER = "HP Window"
P_WINDOW = "hp_window"           # JSON: wall, opening, style, overrides, inside (+1 or -1 on the wall normal)
P_STYLES = "hp_window_styles"    # scene JSON: {style name: {param: value}}
DEFAULT_STYLE = "Windows"
MAX_CASEMENTS = 3

STYLE_PARAMS = {
    "casements": ("Casements", "int"),
    "vertical_bars": ("Vertical Bars", "int"),
    "horizontal_bars": ("Horizontal Bars", "int"),
    "frame_width_cm": ("Frame Width", 0.01),
    "frame_depth_cm": ("Frame Depth", 0.01),
    "casement_width_cm": ("Casement Width", 0.01),
    "inset_cm": ("Inset", 0.01),
    "window_board": ("Window Board", "bool"),
    "board_overhang_cm": ("Board Overhang", 0.01),
    "frame_material": ("Frame Material", "material"),
    "glass_material": ("Glass Material", "material"),
    "board_material": ("Board Material", "material"),
    "sill_material": ("Sill Material", "material"),
}
DEFAULT_STYLE_VALUES = {"casements": 2, "vertical_bars": 0, "horizontal_bars": 0, "frame_width_cm": 4.5,
                        "frame_depth_cm": 11.5, "casement_width_cm": 5.5, "inset_cm": 4.0, "window_board": True,
                        "board_overhang_cm": 2.5, "frame_material": "MAT Window White",
                        "glass_material": "MAT Window Glass", "board_material": "MAT Window Board",
                        "sill_material": "MAT Window Sill"}
GLASS = 0.006          # pane thickness, metres
BOARD = 0.022          # window board thickness
SILL = 0.01            # outside sill (bleck) thickness
SILL_LIP = 0.04        # how far the sill reaches out from the wall

KIND = parts.Kind("window", "Window", GROUP, MODIFIER, P_WINDOW, P_STYLES, DEFAULT_STYLE, STYLE_PARAMS,
                  DEFAULT_STYLE_VALUES, words=("window",))


# --- the node group ------------------------------------------------------------------------

def _casement(t, s, cw, ch, CW, CD, NV, NH, MF, MG):
    """One casement (båge) with its hinge edge at x = 0, the outer face at y = 0, the bottom at
    z = 0, reaching towards +x (s = 1) or -x (s = -1) and into +y by CD."""
    yc = t.mul(CD, 0.5)
    gw = t.sub(cw, t.mul(CW, 2.0))
    gh = t.sub(ch, t.mul(CW, 2.0))
    mid = t.mul(cw, 0.5 * s)
    frame = [
        t.box((CW, CD, ch), (t.mul(CW, 0.5 * s), yc, t.mul(ch, 0.5))),
        t.box((CW, CD, ch), (t.mul(t.sub(cw, t.mul(CW, 0.5)), s), yc, t.mul(ch, 0.5))),
        t.box((gw, CD, CW), (mid, yc, t.mul(CW, 0.5))),
        t.box((gw, CD, CW), (mid, yc, t.sub(ch, t.mul(CW, 0.5)))),
    ]
    # glazing bars (spröjs) on both faces of the glass, kept off the glass and off each other
    vpitch = t.div(gw, t.add(NV, 1.0))
    hpitch = t.div(gh, t.add(NH, 1.0))
    for face in (1.0, -1.0):
        yv = t.add(yc, face * (GLASS / 2 + 0.001 + 0.005))
        yh = t.add(yc, face * (GLASS / 2 + 0.0015 + 0.004))
        frame.append(t.stack(NV, (0.02, 0.01, gh), (t.mul(t.add(CW, vpitch), s), yv, t.mul(ch, 0.5)),
                             (t.mul(vpitch, s), 0.0, 0.0)))
        frame.append(t.stack(NH, (gw, 0.008, 0.02), (mid, yh, t.add(CW, hpitch)), (0.0, 0.0, hpitch)))
    glass = t.material(t.box((gw, GLASS, gh), (mid, yc, t.mul(ch, 0.5))), MG)
    return t.join(t.material(t.join(*frame), MF), glass)


def build_group():
    t = gn.Tree(GROUP)
    W = t.input("Width", "NodeSocketFloat", 1.2, 0.2, 6.0, "DISTANCE", "Wall opening width")
    H = t.input("Height", "NodeSocketFloat", 1.2, 0.2, 3.0, "DISTANCE", "Wall opening height")
    T = t.input("Wall Thickness", "NodeSocketFloat", 0.3, 0.05, 0.8, "DISTANCE")
    NC = t.input("Casements", "NodeSocketInt", 2, 1, MAX_CASEMENTS, desc="Opening parts side by side")
    NV = t.input("Vertical Bars", "NodeSocketInt", 0, 0, 6, desc="Glazing bars per casement")
    NH = t.input("Horizontal Bars", "NodeSocketInt", 0, 0, 6, desc="Glazing bars per casement")
    FW = t.input("Frame Width", "NodeSocketFloat", 0.045, 0.02, 0.15, "DISTANCE")
    FD = t.input("Frame Depth", "NodeSocketFloat", 0.115, 0.04, 0.3, "DISTANCE")
    CW = t.input("Casement Width", "NodeSocketFloat", 0.055, 0.02, 0.15, "DISTANCE")
    IN = t.input("Inset", "NodeSocketFloat", 0.04, 0.0, 0.5, "DISTANCE", "From the outside face of the wall")
    WB = t.input("Window Board", "NodeSocketBool", True)
    BO = t.input("Board Overhang", "NodeSocketFloat", 0.025, 0.0, 0.15, "DISTANCE")
    OA = t.input("Open Angle", "NodeSocketFloat", 0.0, 0.0, math.radians(100), "ANGLE")
    MF = t.input("Frame Material", "NodeSocketMaterial")
    MG = t.input("Glass Material", "NodeSocketMaterial")
    MB = t.input("Board Material", "NodeSocketMaterial")
    MS = t.input("Sill Material", "NodeSocketMaterial")

    half_t = t.mul(T, 0.5)
    y_out = t.add(t.mul(half_t, -1.0), IN)          # the frame's outer face
    y_in = t.add(y_out, FD)                         # the frame's inner face
    yf = t.add(y_out, t.mul(FD, 0.5))
    # frame (karm)
    jx = t.sub(t.mul(W, 0.5), t.mul(FW, 0.5))
    wi = t.sub(W, t.mul(FW, 2.0))
    hi = t.sub(H, t.mul(FW, 2.0))
    frame = t.join(
        t.box((FW, FD, H), (t.mul(jx, -1.0), yf, t.mul(H, 0.5))),
        t.box((FW, FD, H), (jx, yf, t.mul(H, 0.5))),
        t.box((wi, FD, FW), (0.0, yf, t.mul(FW, 0.5))),
        t.box((wi, FD, FW), (0.0, yf, t.sub(H, t.mul(FW, 0.5)))))
    frame = t.material(frame, MF)

    # casements: built for 1..MAX_CASEMENTS side by side, the left half hinged left
    CD = t.mul(FD, 0.5)
    yc0 = t.add(y_out, t.mul(FD, 0.15))
    layouts = []
    for k in range(1, MAX_CASEMENTS + 1):
        cw = t.div(wi, float(k))
        pieces = []
        for i in range(k):
            left = i < (k + 1) // 2
            s = 1.0 if left else -1.0
            hx = t.add(t.mul(wi, -0.5), t.mul(cw, float(i if left else i + 1)))
            c = _casement(t, s, cw, hi, CW, CD, NV, NH, MF, MG)
            pieces.append(t.move(c, (hx, yc0, FW), rot_z=t.mul(OA, -s)))
        layouts.append(t.join(*pieces))
    casements = t.pick(t.sub(NC, 1.0), layouts)

    # window board (fönsterbänk) inside: one piece in the reveal, one lip in front of the wall
    reveal = t.math("MAXIMUM", t.sub(half_t, y_in), 0.001)
    board = t.join(
        t.box((W, reveal, BOARD), (0.0, t.add(y_in, t.mul(reveal, 0.5)), BOARD / 2)),
        t.box((t.add(W, t.mul(BO, 2.0)), t.math("MAXIMUM", BO, 0.001), BOARD),
              (0.0, t.add(half_t, t.mul(t.math("MAXIMUM", BO, 0.001), 0.5)), BOARD / 2)))
    board = t.gswitch(WB, t.join(), t.material(board, MB))
    # sill (bleck) outside
    inset = t.math("MAXIMUM", IN, 0.001)
    sill = t.material(t.join(
        t.box((W, inset, SILL), (0.0, t.sub(y_out, t.mul(inset, 0.5)), SILL / 2)),
        t.box((t.add(W, 0.04), SILL_LIP, SILL),
              (0.0, t.sub(t.mul(half_t, -1.0), SILL_LIP / 2), SILL / 2))), MS)
    return t.output(t.join(frame, casements, board, sill))


def group():
    ng = bpy.data.node_groups.get(GROUP)
    return ng if ng is not None else build_group()


def _materials():
    util.material("MAT Window White", util.hex_color("#f4f3ef"), 0.4).use_fake_user = True
    util.material("MAT Window Board", util.hex_color("#e9e7e1"), 0.3).use_fake_user = True
    util.material("MAT Window Sill", util.hex_color("#6f7274"), 0.35).use_fake_user = True
    g = bpy.data.materials.get("MAT Window Glass")
    if g is None:
        g = util.material("MAT Window Glass", util.hex_color("#dfe9ee"), 0.03, alpha=0.2)
        b = util.principled(g)
        if b is not None and "Transmission Weight" in b.inputs:
            b.inputs["Transmission Weight"].default_value = 1.0
    g.use_fake_user = True


# --- placing windows -------------------------------------------------------------------------

def _place(o, d, op):
    wall, wd, a, direction, normal, c_off = walls.segment_frame(d["wall"], op["segment"])
    s = (op["offset_cm"] + op["width_cm"] / 2.0) * util.CM
    p = geom.add(geom.add(a, geom.mul(direction, s)), geom.mul(normal, c_off))
    o.location = (p[0], p[1], wall.matrix_world.translation.z + op.get("sill_cm", 0.0) * util.CM)
    turn = 0.0 if d.get("inside", 1) > 0 else math.pi
    o.rotation_euler = (0.0, 0.0, math.atan2(direction[1], direction[0]) + turn)
    mod = KIND.mod(o)
    gn.set_input(mod, "Width", op["width_cm"] * util.CM)
    gn.set_input(mod, "Height", op["height_cm"] * util.CM)
    gn.set_input(mod, "Wall Thickness", wd["thickness_cm"] * util.CM)
    o.update_tag()


def _inside_side(wall, segment, offset_cm, width_cm, inside):
    """+1 when the room is on the wall's left normal, -1 when on the right; and the room's name."""
    _o, wd, a, direction, normal, c_off = walls.segment_frame(wall, segment)
    s = (offset_cm + width_cm / 2.0) * util.CM
    centre = geom.add(geom.add(a, geom.mul(direction, s)), geom.mul(normal, c_off))
    reach = wd["thickness_cm"] * util.CM / 2.0 + 0.3
    rooms = [inside] if inside else [r["room"] for r in walls.rooms()]
    for room in rooms:
        poly = walls.room_polygon(room)
        if geom.point_in_polygon(geom.add(centre, geom.mul(normal, reach)), poly):
            return 1, room
        if geom.point_in_polygon(geom.add(centre, geom.mul(normal, -reach)), poly):
            return -1, room
    if inside:
        raise HPError("The window is not on a wall of '%s'" % inside)
    return 1, None


def add_window(wall, segment=None, offset_cm=None, width_cm=120.0, height_cm=120.0, sill_cm=90.0, inside=None,
               house_style=DEFAULT_STYLE, name=None, at_cm=None, **params):
    """Make a window opening in a wall and put a window in it.

    offset_cm: from the segment's first point to the near edge of the opening.
    at_cm: instead of segment and offset_cm, the centre of the window in plan cm (x, y).
    sill_cm: from the floor to the bottom of the opening (Swedish windows: often 80-90 cm).
    inside: the room the window belongs to. Without it, the room on either side is found;
    the window board goes on that side and the sill on the other.
    house_style: the house style to follow (default 'Windows'); extra params (see
    set_style) override it for this window only, e.g. casements=1.
    """
    segment, offset_cm = walls.resolve_position(wall, segment, offset_cm, width_cm, at_cm)
    KIND.validate(params)
    _materials()
    side, room = _inside_side(wall, segment, offset_cm, width_cm, inside)
    oid = walls.add_opening(wall, segment, offset_cm, width_cm, height_cm, sill_cm, kind="window")["opening_id"]
    try:
        wobj, _wd, op = walls.find_opening(wall, oid)
        label = name or N.item_name("Window", room or wobj.name)
        o = bpy.data.objects.new(util.unique_object_name(label), bpy.data.meshes.new(label))
        util.get_collection("Windows", util.top(N.HOUSE)).objects.link(o)
        mod = o.modifiers.new(MODIFIER, "NODES")
        mod.node_group = group()
        d = {"wall": wobj.name, "opening": oid, "style": house_style, "overrides": dict(params), "inside": side}
        util.set_json(o, P_WINDOW, d)
        o[N.P_KIND] = "window"
        if room:
            o[N.P_ROOM] = room
        KIND.apply_style(o, d)
        _place(o, d, op)
        o.lock_location = o.lock_rotation = o.lock_scale = (True, True, True)
    except Exception:
        walls.remove_opening(wall, oid)
        raise
    bpy.context.view_layer.update()
    return util.report(object=o.name, opening_id=oid, **window_info(o.name)["window"])


def set_part(name, width_cm=None, height_cm=None, offset_cm=None, sill_cm=None, open_angle_deg=None,
             flip_inside=False, **params):
    """Change one window. Size, position and sill height change the wall opening too. Look
    values given here are this window's own (reset_part removes them)."""
    o, d = KIND.get(name)
    mod = KIND.mod(o)
    changes = {k: float(v) for k, v in (("width_cm", width_cm), ("height_cm", height_cm),
                                        ("offset_cm", offset_cm), ("sill_cm", sill_cm)) if v is not None}
    if flip_inside:
        d["inside"] = -d.get("inside", 1)
        util.set_json(o, P_WINDOW, d)
    if changes or flip_inside:
        op = walls.update_opening(d["wall"], d["opening"], **changes) if changes else \
            walls.find_opening(d["wall"], d["opening"])[2]
        _place(o, d, op)
    if open_angle_deg is not None:
        gn.set_input(mod, "Open Angle", math.radians(max(0.0, min(100.0, open_angle_deg))))
    if params:
        KIND.set_own(o, d, params)
    o.update_tag()
    bpy.context.view_layer.update()
    return window_info(o.name)


def reset_part(name):
    """Remove a window's own look values, so it follows its house style again."""
    return window_info(KIND.reset(name).name)


def set_style(house_style=DEFAULT_STYLE, **params):
    """Change a window house style, e.g. set_style("Windows", casements=2, vertical_bars=1)."""
    n = KIND.set_style(house_style, **params)
    return util.report(house_style=house_style, kind="window", values=KIND.style_values(house_style), parts=n,
                       windows=n)


def window_info(name):
    o, d = KIND.get(name)
    mod = KIND.mod(o)
    _w, _wd, op = walls.find_opening(d["wall"], d["opening"])
    info = {"wall": d["wall"], "segment": op["segment"], "offset_cm": op["offset_cm"],
            "width_cm": op["width_cm"], "height_cm": op["height_cm"], "sill_cm": op.get("sill_cm", 0.0),
            "room": o.get(N.P_ROOM), "house_style": d["style"], "own_values": d.get("overrides", {}),
            "values": {p: KIND.from_node(p, mod) for p in STYLE_PARAMS},
            "open_angle_deg": round(math.degrees(gn.get_input(mod, "Open Angle")), 1)}
    return util.report(object=o.name, window=info)


info = window_info


def windows():
    return [window_info(o.name)["window"] | {"object": o.name} for o in KIND.objects()]


def check_issues(fix=None):
    issues = []
    for o in KIND.objects():
        d = util.get_json(o, P_WINDOW)
        try:
            _wobj, wd, op = walls.find_opening(d["wall"], d["opening"])
        except HPError as e:
            issues.append({"object": o.name, "problem": str(e)})
            continue
        mod = KIND.mod(o)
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
        issue = {"object": o.name, "window_vs_opening": diff}
        if fix == "door" and ("width_cm" in diff or "height_cm" in diff):
            op = walls.update_opening(d["wall"], d["opening"], width_cm=round(w, 2), height_cm=round(h, 2))
            issue["fixed"] = "opening resized to the window"
        if fix in ("wall", "door"):
            _place(o, d, op)
            issue.setdefault("fixed", "window follows the opening")
        issues.append(issue)
    return issues


KIND.module = __import__("sys").modules[__name__]
