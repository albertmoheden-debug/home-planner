# SPDX-License-Identifier: GPL-3.0-or-later
"""Colours, wallpaper and the surfaces of each room (floor, walls, ceiling).

- Colours: create_color makes a material from a hex or RGB code (exact), an NCS code
  (converted by formula: approximate) or a colour the AI picked from a description or photo
  (approximate). The material remembers where its colour came from.
- Wallpaper: create_wallpaper puts a straightened photo of a wallpaper on a material, at its
  real pattern size, projected so no UV maps are needed.
- Room surfaces: the house has defaults for floors, walls and ceilings, and every room can
  have its own. Walls are painted per side, so a wall between two rooms can have two colours.
  Nothing changes until a default or a room value is set, and clearing it restores how the
  surface was built.
"""

import math

import bpy
from mathutils import Vector

from . import geom, parts, util, walls
from . import naming as N
from .util import HPError

P_ROOM_SURFACES = "hp_room_surfaces"    # scene JSON: {"house": {part: material}, "rooms": {room: {part: material}}}
P_COLOR = "hp_color"                    # material JSON: where the colour came from
P_ORIG_NAME = "hp_orig_material"        # floor or ceiling object: its material before painting
ORIG_ATTR = "hp_orig_material_index"    # face attribute on painted walls and ceilings
PARTS = ("floor", "walls", "ceiling")
CEILING_PREFIXES = ("Innertak", "Ceiling", "Tak")


# --- colours ----------------------------------------------------------------------------------

def ncs_to_hex(code):
    """An NCS code such as 'NCS S 1050-Y90R', 'S 0502-Y' or '2000-N' as '#rrggbb'.

    NCS is defined by visual samples, so any formula is approximate: compare with a paint
    sample before buying. (The conversion follows the widely used w3color formula.)
    """
    import re
    c = code.upper().replace("(", " ").replace(")", " ").strip()
    m = re.match(r"^(?:NCS\s*)?(?:S\s*)?(\d{2})(\d{2})\s*-\s*(N|[YRBG])(?:(\d{2})([YRBG]))?$", c)
    if not m:
        raise HPError("Not an NCS code: '%s' (like 'NCS S 1050-Y90R' or 'S 0502-Y')" % code)
    black, chroma, hue = int(m.group(1)), int(m.group(2)), m.group(3)
    pct = int(m.group(4) or 0)
    if hue == "N":
        g = int((1 - black / 100.0) * 255)
        return "#%02x%02x%02x" % (g, g, g)
    black1 = 1.05 * black - 5.25
    sq = math.sqrt

    def safe(x):
        return sq(max(0.0, x))
    if hue == "Y" and pct <= 60:
        red = 1.0
    elif (hue == "Y" and pct > 60) or (hue == "R" and pct <= 80):
        f = pct - 60 if hue == "Y" else pct + 40
        red = (safe(14884 - f * f) - 22) / 100
    elif (hue == "R" and pct > 80) or hue == "B":
        red = 0.0
    else:   # G
        f = pct - 170
        red = (safe(33800 - f * f) - 70) / 100
    if hue == "Y" and pct <= 80:
        blue = 0.0
    elif (hue == "Y" and pct > 80) or (hue == "R" and pct <= 60):
        f = (pct - 80) + 20.5 if hue == "Y" else (pct + 20) + 20.5
        blue = (104 - safe(11236 - f * f)) / 100
    elif (hue == "R" and pct > 60) or (hue == "B" and pct <= 80):
        f = (pct - 60) - 60 if hue == "R" else (pct + 40) - 60
        blue = (safe(10000 - f * f) - 10) / 100
    elif (hue == "B" and pct > 80) or (hue == "G" and pct <= 40):
        f = (pct - 80) - 131 if hue == "B" else (pct + 20) - 131
        blue = (122 - safe(19881 - f * f)) / 100
    else:
        blue = 0.0
    if hue == "Y":
        green = (85 - 17 / 20 * pct) / 100
    elif hue == "R" and pct <= 60:
        green = 0.0
    elif hue == "R":
        f = (pct - 60) + 35
        green = (67.5 - safe(5776 - f * f)) / 100
    elif hue == "B" and pct <= 60:
        f = pct - 68.5
        green = (6.5 + safe(7044.5 - f * f)) / 100
    elif hue == "B" or (hue == "G" and pct <= 60):
        green = 0.9
    else:
        green = (90 - (pct - 60) / 8) / 100
    mean = (red + green + blue) / 3
    r2, g2, b2 = (((mean - x) * (100 - chroma) / 100) + x for x in (red, green, blue))
    top = max(r2, g2, b2)
    if top <= 0:
        top = 1.0
    out = [int(max(0, min(255, (x / top) * (100 - black1) / 100 * 255))) for x in (r2, g2, b2)]
    return "#%02x%02x%02x" % tuple(out)


def create_color(label, hex=None, ncs=None, rgb=None, approximate=False, source=None,  # noqa: A002
                 roughness=0.6, use=("walls", "ceiling")):
    """Make a paint or surface colour 'MAT <label>' from one of:
    hex ('#e8e1d4'), rgb ((232, 225, 212), 0-255), or ncs ('NCS S 0502-Y').

    hex and rgb are exact. An NCS code is converted by formula and marked approximate.
    When the AI picks the colour from a description or a photo, pass approximate=True and
    source='description: warm grey from the paint chart' (or 'photo: ...'), so the answer
    and the panel can say it is a guess. Calling again with the same label updates it.
    use: where the panel offers it: ("walls", "ceiling") for paint, ("floor",) for a floor colour.
    """
    given = [x is not None for x in (hex, ncs, rgb)]
    if sum(given) != 1:
        raise HPError("Give exactly one of hex, rgb or ncs")
    kind = "hex"
    code = hex
    if rgb is not None:
        if len(rgb) != 3 or not all(0 <= int(v) <= 255 for v in rgb):
            raise HPError("rgb is three numbers 0-255, e.g. (232, 225, 212)")
        hex = "#%02x%02x%02x" % tuple(int(v) for v in rgb)
        kind, code = "rgb", list(rgb)
    elif ncs is not None:
        hex = ncs_to_hex(ncs)
        kind, code = "ncs", ncs
        approximate = True
        source = source or "NCS converted by formula: compare with a paint sample"
    name = N.material_name(label)
    m = util.material(name, util.hex_color(hex), roughness)
    b = util.principled(m)
    if b is not None:
        b.inputs["Base Color"].default_value = util.hex_color(hex) + (1.0,)
        b.inputs["Roughness"].default_value = roughness
    m.diffuse_color = util.hex_color(hex) + (1.0,)
    m.use_fake_user = True
    info = {"kind": kind, "code": code, "hex": hex, "approximate": bool(approximate), "source": source}
    util.set_json(m, P_COLOR, info)
    _mark_use(m, use)
    return util.report(material=m.name, **info)


def create_wallpaper(label, image_path, repeat_width_cm, repeat_height_cm=None, roughness=0.7, use=("walls",)):
    """Make a wallpaper material 'MAT <label>' from a straightened photo of one pattern repeat
    (or a known piece), repeat_width_cm wide. The pattern is projected from the sides, so it
    keeps its real size on any wall without UV maps. Straighten the photo first with a folding
    rule or an A4 sheet in it (see recipe-colors-and-surfaces.md)."""
    import os
    if not os.path.isfile(image_path):
        raise HPError("No image at '%s'" % image_path)
    img = bpy.data.images.load(image_path, check_existing=True)
    h_cm = repeat_height_cm or repeat_width_cm * img.size[1] / max(1, img.size[0])
    name = N.material_name(label)
    m = bpy.data.materials.get(name) or util.material(name)
    nt = m.node_tree
    bsdf = util.principled(m)
    for n in list(nt.nodes):
        if n.type in ("TEX_IMAGE", "MAPPING", "TEX_COORD"):
            nt.nodes.remove(n)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.projection = "BOX"
    tex.projection_blend = 0.0
    mp.inputs["Scale"].default_value = (100.0 / repeat_width_cm, 100.0 / repeat_width_cm, 100.0 / h_cm)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    tc.location, mp.location, tex.location = (-900, 0), (-700, 0), (-450, 0)
    m.use_fake_user = True
    util.set_json(m, P_COLOR, {"kind": "wallpaper", "image": image_path, "repeat_cm": [repeat_width_cm, round(h_cm, 1)],
                               "approximate": False, "source": "photo"})
    _mark_use(m, use)
    return util.report(material=m.name, repeat_cm=[repeat_width_cm, round(h_cm, 1)])


def add_wall_texture(material, normal_map=None, roughness_map=None, strength=0.35, size_cm=200):
    """Give a paint material a slight plaster feel for renders: a normal map (bumps) and an
    optional roughness map, projected from the sides at size_cm a tile, so no UV maps are
    needed. Use a CC0 texture (tools/fetch_polyhaven.py texture beige_wall_001). The colour
    stays as it is. strength 0.2–0.5 reads as painted plaster; 0 takes the texture off again.
    Without maps, the bundled painted plaster (beige_wall_001, CC0) is used."""
    import os
    if normal_map is None:
        from . import sky
        normal_map = sky.bundled_path("textures", "beige_wall_001_nor_gl_2k.jpg")
        roughness_map = roughness_map or sky.bundled_path("textures", "beige_wall_001_rough_2k.jpg")
    m = bpy.data.materials.get(material)
    if m is None or not m.use_nodes:
        raise HPError("No node material '%s'" % material)
    for p in [normal_map] + ([roughness_map] if roughness_map else []):
        if not os.path.isfile(p):
            raise HPError("No image at '%s'" % p)
    if size_cm <= 0:
        raise HPError("size_cm must be above 0")
    nt = m.node_tree
    bsdf = util.principled(m)
    for n in [n for n in nt.nodes if n.name.startswith("HP wall")]:
        nt.nodes.remove(n)
    if strength <= 0:
        return util.report(material=m.name, removed=True)

    def node(kind, name, x):
        n = nt.nodes.new(kind)
        n.name = n.label = name
        n.location = (x, -400)
        return n

    def image(path, name):
        t = node("ShaderNodeTexImage", name, -500)
        t.image = bpy.data.images.load(path, check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        t.projection, t.projection_blend = "BOX", 0.3
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t

    tc = node("ShaderNodeTexCoord", "HP wall coord", -1000)
    mp = node("ShaderNodeMapping", "HP wall map", -800)
    s = 100.0 / size_cm
    mp.inputs["Scale"].default_value = (s, s, s)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nor = image(normal_map, "HP wall normal tex")
    nm = node("ShaderNodeNormalMap", "HP wall normal", -250)
    nm.inputs["Strength"].default_value = strength
    nt.links.new(nor.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if roughness_map:
        base = bsdf.inputs["Roughness"].default_value
        rgh = image(roughness_map, "HP wall rough tex")
        mr = node("ShaderNodeMapRange", "HP wall rough range", -250)
        mr.inputs["To Min"].default_value = max(0.0, base - 0.1)
        mr.inputs["To Max"].default_value = min(1.0, base + 0.08)
        nt.links.new(rgh.outputs["Color"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    return util.report(material=m.name, strength=strength, size_cm=size_cm, roughness=bool(roughness_map))


def _mark_use(m, use):
    use = [use] if isinstance(use, str) else list(use or ())
    bad = [u for u in use if u not in PARTS]
    if bad:
        raise HPError("use is a list of %s" % list(PARTS))
    m["hp_for"] = sorted(set(list(m.get("hp_for") or []) + use))


def choices(part):
    """The materials the panel offers for a floor, walls or ceiling: those made for it (use=...),
    chosen for it before, and those on that part somewhere in the house now (the hall's floor
    can go in the kitchen too). Not every material in the file: no knobs or glass on a floor."""
    if part not in PARTS:
        raise HPError("part must be one of %s" % list(PARTS))
    out = []

    def add(m):
        if m is not None and m not in out:
            out.append(m)
    for m in bpy.data.materials:
        info = util.get_json(m, P_COLOR, None)
        made_for = list(m.get("hp_for") or [])
        if not made_for and info:      # colours made before 'use' existed
            made_for = ["walls"] if info.get("kind") == "wallpaper" else ["walls", "ceiling"]
        if part in made_for:
            add(m)
    reg = _registry()
    for d in [reg["house"]] + list(reg["rooms"].values()):
        add(bpy.data.materials.get(d.get(part) or ""))
    objs = {"floor": _floors(), "walls": _wall_objects(), "ceiling": [o for o, _r in _ceiling_objects()]}[part]
    for o in objs:
        for s in o.material_slots:
            add(s.material)
    return util.report(part=part, materials=[m.name for m in out])


def color_info(material):
    m = bpy.data.materials.get(material)
    if m is None:
        raise HPError("No material '%s'" % material)
    return util.get_json(m, P_COLOR, None)


# --- room surfaces ------------------------------------------------------------------------------

def _registry():
    r = util.get_json(bpy.context.scene, P_ROOM_SURFACES, {}) or {}
    r.setdefault("house", {})
    r.setdefault("rooms", {})
    return r


def _choice(reg, room, part):
    """(material name or None, 'room' | 'house' | None)."""
    m = reg["rooms"].get(room, {}).get(part)
    if m:
        return m, "room"
    m = reg["house"].get(part)
    if m:
        return m, "house"
    return None, None


def _floors():
    return [o for o in bpy.data.objects if o.get(N.P_KIND) == "floor" and o.get(N.P_ROOM) and o.type == "MESH"]


def _room_polys():
    out = []
    for o in _floors():
        mw = o.matrix_world
        out.append((o[N.P_ROOM], [tuple((mw @ v.co)[:2]) for v in o.data.vertices], mw.translation.z))
    return out


def _room_at(p, polys):
    for room, poly, _z in polys:
        if geom.point_in_polygon(p, poly):
            return room
    return None


def _wall_objects():
    return [o for o in bpy.data.objects if o.type == "MESH" and
            ((o.get(N.P_KIND) == "wall" and util.get_json(o, N.P_WALL)) or o.get("hp_wall_surface"))]


def _ceiling_objects():
    """Ceiling objects with their room: kind 'ceiling', or in a collection '<Innertak/Ceiling> · <Room>'."""
    out = []
    rooms = {o[N.P_ROOM] for o in _floors()}
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        if o.get(N.P_KIND) == "ceiling" and o.get(N.P_ROOM) in rooms:
            out.append((o, o[N.P_ROOM]))
            continue
        for c in o.users_collection:
            p = N.split(c.name)
            if len(p) == 2 and p[0] in CEILING_PREFIXES and p[1] in rooms:
                out.append((o, p[1]))
                break
    return out


def _slot(me, m):
    """Index of material m in mesh me, appended if missing."""
    for i, x in enumerate(me.materials):
        if x == m:
            return i
    me.materials.append(m)
    return len(me.materials) - 1


def _single_user(o):
    if o.data.users > 1:
        o.data = o.data.copy()


def _paint_faces(o, pick):
    """Give each face the material pick(face centre, face normal) returns, or its original one
    when pick returns None. The original index is kept in a face attribute the first time."""
    me = o.data
    orig = me.attributes.get(ORIG_ATTR)
    mw = o.matrix_world
    nm = mw.to_3x3().inverted_safe().transposed()
    wanted = []
    for p in me.polygons:
        c = mw @ p.center
        n = (nm @ p.normal).normalized()
        wanted.append(pick(c, n))
    if orig is None and not any(wanted):
        return 0
    if orig is None:
        _single_user(o)
        me = o.data
        orig = me.attributes.new(ORIG_ATTR, "INT", "FACE")
        orig.data.foreach_set("value", [p.material_index for p in me.polygons])
    vals = [0] * len(me.polygons)
    orig.data.foreach_get("value", vals)
    n = 0
    for p, w, o_idx in zip(me.polygons, wanted, vals):
        idx = _slot(me, bpy.data.materials[w]) if w else o_idx
        if p.material_index != idx:
            p.material_index = idx
        n += bool(w)
    me.update()
    return n


def _set_object_material(o, m):
    """Floor objects: one material for the whole object; the original is remembered."""
    if P_ORIG_NAME not in o:
        cur = o.material_slots[0].material if o.material_slots else None
        o[P_ORIG_NAME] = cur.name if cur else ""
    if m is None:
        name = o.get(P_ORIG_NAME, "")
        m = bpy.data.materials.get(name) if name else None
        if P_ORIG_NAME in o:
            del o[P_ORIG_NAME]
    if not o.data.materials:
        o.data.materials.append(m)
    elif o.data.users > 1:
        o.material_slots[0].link = "OBJECT"
        o.material_slots[0].material = m
    else:
        o.data.materials[0] = m


def apply_all():
    """Paint every floor, wall and ceiling from the house defaults and the rooms' own values."""
    reg = _registry()
    if not reg["house"] and not reg["rooms"] and not any(o.get(P_ORIG_NAME) is not None for o in _floors()) \
            and not any(ORIG_ATTR in o.data.attributes for o in _wall_objects()):
        return {"floors": 0, "wall_faces": 0, "ceiling_faces": 0}
    counts = {"floors": 0, "wall_faces": 0, "ceiling_faces": 0}
    for o in _floors():
        m, how = _choice(reg, o[N.P_ROOM], "floor")
        if m or P_ORIG_NAME in o:
            _set_object_material(o, bpy.data.materials.get(m) if m else None)
            counts["floors"] += bool(m)
    polys = _room_polys()

    def wall_pick(c, n):
        if abs(n.z) > 0.3:
            return None
        h = Vector((n.x, n.y)).normalized() if Vector((n.x, n.y)).length > 1e-6 else Vector((0, 0))
        room = _room_at((c.x + h.x * 0.05, c.y + h.y * 0.05), polys)
        return _choice(reg, room, "walls")[0] if room else None
    for o in _wall_objects():
        counts["wall_faces"] += _paint_faces(o, wall_pick)
    for o, room in _ceiling_objects():
        m, _how = _choice(reg, room, "ceiling")
        counts["ceiling_faces"] += _paint_faces(o, lambda c, n, m=m: m if n.z < -0.7 else None)
    return counts


parts.ON_CHANGE["finishes"] = apply_all


def set_room_surface(part, material, room=None):
    """Choose the floor, walls or ceiling material, for one room or (room=None) as the house
    default that every room without its own value follows. material=None removes the choice:
    the room follows the house again, or the house goes back to how it was built.
    Walls are painted on the room's side only."""
    if part not in PARTS:
        raise HPError("part must be one of %s" % list(PARTS))
    if material is not None and material not in bpy.data.materials:
        raise HPError("No material '%s' (make it with create_color or create_wallpaper)" % material)
    reg = _registry()
    if room is not None and room not in {o[N.P_ROOM] for o in _floors()}:
        raise HPError("No room '%s'. Rooms: %s" % (room, sorted({o[N.P_ROOM] for o in _floors()})))
    target = reg["house"] if room is None else reg["rooms"].setdefault(room, {})
    if material is None:
        target.pop(part, None)
    else:
        target[part] = material
        bpy.data.materials[material].use_fake_user = True
        _mark_use(bpy.data.materials[material], part)
    if room is not None and not reg["rooms"][room]:
        reg["rooms"].pop(room)
    util.set_json(bpy.context.scene, P_ROOM_SURFACES, reg)
    counts = apply_all()
    return util.report(room=room or "(whole house)", part=part, material=material, painted=counts)


def room_surfaces(room=None):
    """Floor, walls and ceiling of every room (or one): the material and where it comes from
    ('room', 'house' or 'as built'), and whether its colour is approximate."""
    reg = _registry()
    rooms = sorted({o[N.P_ROOM] for o in _floors()})
    if room is not None:
        if room not in rooms:
            raise HPError("No room '%s'. Rooms: %s" % (room, rooms))
        rooms = [room]
    has_ceiling = {r for _o, r in _ceiling_objects()}
    out = []
    for r in rooms:
        row = {"room": r}
        for part in PARTS:
            if part == "ceiling" and r not in has_ceiling:
                row[part] = None
                continue
            m, how = _choice(reg, r, part)
            info = color_info(m) if m else None
            row[part] = {"material": m, "from": how or "as built",
                         "approximate": bool(info and info.get("approximate"))}
        out.append(row)
    return util.report(house=reg["house"], rooms=out)


def wall_materials():
    """The materials on the house's walls (the painted sides)."""
    out = []
    for o in _wall_objects():
        for s in o.material_slots:
            if s.material and s.material.use_nodes and s.material not in out:
                out.append(s.material)
    return out


def set_wall_plaster(on=True, strength=0.35):
    """Plaster feel on every wall colour at once (the bundled texture), or off again."""
    mats = wall_materials()
    if not mats:
        raise HPError("No walls known yet: build them with draw_walls or adopt_house first")
    for m in mats:
        add_wall_texture(m.name, strength=strength if on else 0)
    bpy.context.scene["hp_wall_plaster"] = bool(on)
    return util.report(materials=[m.name for m in mats], plaster=bool(on))
