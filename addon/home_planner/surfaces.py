# SPDX-License-Identifier: GPL-3.0-or-later
"""Material per surface: a named surface (e.g. 'Fronts · Kitchen') and a list of material options.

Objects are tagged with hp_surface (and hp_surface_slot, the material slot to change).
The scene keeps the registry in hp_surfaces: {surface: {"options": [...], "current": ...}}.
"""

import bpy

from . import util
from . import naming as N
from .util import HPError


def _registry():
    return util.get_json(bpy.context.scene, N.P_SURFACES, {}) or {}


def _save(reg):
    util.set_json(bpy.context.scene, N.P_SURFACES, reg)


def create_material(label, color_hex, roughness=0.5):
    """Create a simple colour material named 'MAT <label>' (or return the existing one)."""
    name = N.material_name(label)
    m = util.material(name, util.hex_color(color_hex), roughness)
    m.use_fake_user = True          # kept in the file even while no object uses it
    return util.report(material=m.name)


def create_surface(surface, room, objects, options, slot=0):
    """Define a surface and its material options, e.g.
    create_surface('Fronts', 'Kitchen', ['Cabinet · Kitchen', ...], ['MAT Oak', 'MAT White']).
    The first option is applied now."""
    sname = N.surface_name(surface, room)
    missing = [m for m in options if m not in bpy.data.materials]
    if missing:
        raise HPError("Materials not found: %s (create them with create_material)" % missing)
    for n in objects:
        o = util.obj(n)
        if o.type != "MESH":
            raise HPError("'%s' has no material slots" % n)
        o[N.P_SURFACE] = sname
        o[N.P_SURFACE_SLOT] = int(slot)
    for m in options:
        bpy.data.materials[m].use_fake_user = True   # unused options must survive saving
    reg = _registry()
    reg[sname] = {"options": list(options), "current": options[0]}
    _save(reg)
    set_surface(sname, options[0])
    return util.report(surface=sname, objects=len(objects), options=list(options))


def add_surface_option(surface, material):
    reg = _registry()
    if surface not in reg:
        raise HPError("No surface '%s'" % surface)
    if material not in bpy.data.materials:
        raise HPError("No material '%s'" % material)
    bpy.data.materials[material].use_fake_user = True
    if material not in reg[surface]["options"]:
        reg[surface]["options"].append(material)
    _save(reg)
    return util.report(surface=surface, options=reg[surface]["options"])


def surfaces():
    reg = _registry()
    out = []
    for s, d in reg.items():
        n = sum(1 for o in bpy.data.objects if o.get(N.P_SURFACE) == s)
        out.append({"surface": s, "current": d.get("current"), "options": d.get("options", []), "objects": n})
    return out


def set_surface(surface, material):
    """Give every object of a surface the chosen material option."""
    reg = _registry()
    if surface not in reg:
        raise HPError("No surface '%s'. Surfaces: %s" % (surface, list(reg)))
    if material not in reg[surface]["options"]:
        raise HPError("'%s' is not an option for '%s': %s" % (material, surface, reg[surface]["options"]))
    m = bpy.data.materials[material]
    n = 0
    for o in bpy.data.objects:
        if o.get(N.P_SURFACE) != surface:
            continue
        slot = int(o.get(N.P_SURFACE_SLOT, 0))
        while len(o.material_slots) <= slot:
            o.data.materials.append(None)
        s = o.material_slots[slot]
        if s.link == "OBJECT":
            s.material = m
        elif o.data.users > 1 and any(x.get(N.P_SURFACE) != surface for x in bpy.data.objects if x.data == o.data):
            s.link = "OBJECT"          # shared mesh: change only this object
            s.material = m
        else:
            o.data.materials[slot] = m
        n += 1
    reg[surface]["current"] = material
    _save(reg)
    return util.report(surface=surface, current=material, objects=n)
