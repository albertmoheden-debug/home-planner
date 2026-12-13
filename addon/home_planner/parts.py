# SPDX-License-Identifier: GPL-3.0-or-later
"""What all parametric parts (doors, windows, ...) share: house styles, own values, and
reading and writing the Geometry Nodes inputs in the AI's units.

Each kind of part registers a Kind. The commands set_part, reset_part, set_style and check
work on any part and pass the call to the module of that kind.
"""

import bpy

from . import gn, util
from .util import HPError

REGISTRY = {}     # kind name -> Kind
ON_CHANGE = {}    # name -> function run after doors, windows or wall openings change (trim follows them)


def changed():
    """Tell parts that follow other parts (skirting stops at doors) that something moved."""
    for f in list(ON_CHANGE.values()):
        f()


class Kind:
    """One kind of parametric part.

    params: AI parameter -> (node input, unit), where unit is a float factor from the AI's
    unit to the node's unit (0.01 for cm -> m), or 'int', 'bool', 'menu' or 'material'.
    menus: AI parameter -> the allowed labels of that dropdown.
    """

    def __init__(self, kind, label, group, modifier, prop, styles_prop, default_style, params, defaults,
                 menus=None, module=None, words=(), style_defaults=None):
        self.kind, self.label, self.group, self.modifier = kind, label, group, modifier
        self.prop, self.styles_prop, self.default_style = prop, styles_prop, default_style
        self.params, self.defaults, self.menus = params, defaults, menus or {}
        self.style_defaults = style_defaults or {}     # built-in styles with values of their own
        self.module = module
        self.words = tuple(words) or (kind,)
        REGISTRY[kind] = self

    # --- house styles
    def styles(self):
        return util.get_json(bpy.context.scene, self.styles_prop, {}) or {}

    def style_values(self, name):
        out = dict(self.defaults)
        out.update(self.style_defaults.get(name, {}))
        out.update(self.styles().get(name) or {})
        return out

    def validate(self, params):
        unknown = [p for p in params if p not in self.params]
        if unknown:
            raise HPError("Unknown %s values %s. Known: %s" % (self.label.lower(), unknown, list(self.params)))
        for p, v in params.items():
            self.to_node(p, v)

    def to_node(self, param, value):
        node, unit = self.params[param]
        if unit == "material":
            m = bpy.data.materials.get(value)
            if m is None:
                raise HPError("No material '%s'" % value)
            return node, m
        if unit == "menu":
            if value not in self.menus[param]:
                raise HPError("%s %s must be one of %s" % (self.label, param, list(self.menus[param])))
            return node, value
        try:
            if unit == "int":
                return node, int(value)
            if unit == "bool":
                return node, bool(value)
            return node, float(value) * unit
        except (TypeError, ValueError):
            raise HPError("%s %s must be a number, not %r" % (self.label, param, value)) from None

    def from_node(self, param, mod):
        node, unit = self.params[param]
        v = gn.get_input(mod, node)
        if unit == "material":
            return v.name if v else None
        if unit == "menu":
            return v
        if unit == "int":
            return int(v)
        if unit == "bool":
            return bool(v)
        return round(v / unit, 2)

    # --- objects
    def mod(self, o):
        m = o.modifiers.get(self.modifier)
        if m is None or m.node_group is None:
            raise HPError("'%s' is not a Home Planner %s" % (o.name, self.label.lower()))
        return m

    def get(self, name):
        o = util.obj(name)
        d = util.get_json(o, self.prop)
        if not d:
            raise HPError("'%s' is not a Home Planner %s" % (name, self.label.lower()))
        return o, d

    def objects(self):
        return [o for o in bpy.data.objects if util.get_json(o, self.prop)]

    def apply_style(self, o, d):
        mod = self.mod(o)
        own = d.get("overrides", {})
        for p, v in self.style_values(d["style"]).items():
            node, val = self.to_node(p, own.get(p, v))
            gn.set_input(mod, node, val)
        o.update_tag()

    def set_own(self, o, d, params):
        self.validate(params)
        d.setdefault("overrides", {}).update(params)
        util.set_json(o, self.prop, d)
        self.apply_style(o, d)
        changed()

    def reset(self, name):
        o, d = self.get(name)
        d["overrides"] = {}
        util.set_json(o, self.prop, d)
        self.apply_style(o, d)
        return o

    def set_style(self, house_style, **params):
        self.validate(params)
        reg = self.styles()
        reg.setdefault(house_style, {}).update(params)
        util.set_json(bpy.context.scene, self.styles_prop, reg)
        n = 0
        for o in self.objects():
            d = util.get_json(o, self.prop)
            if d["style"] == house_style:
                self.apply_style(o, d)
                n += 1
        if n:
            changed()
        bpy.context.view_layer.update()
        return n


def kind_of(o):
    for k in REGISTRY.values():
        if util.get_json(o, k.prop):
            return k
    return None


def _kind_for_object(name):
    o = util.obj(name)
    k = kind_of(o)
    if k is None:
        raise HPError("'%s' is not a parametric part (door, window, ...)" % name)
    return k


def _kind_for_style(house_style, kind, params):
    if kind:
        if kind not in REGISTRY:
            raise HPError("kind must be one of %s" % list(REGISTRY))
        return REGISTRY[kind]
    found = [k for k in REGISTRY.values()
             if house_style in k.styles() or house_style == k.default_style or house_style in k.style_defaults]
    if len(found) == 1:
        return found[0]
    low = house_style.lower()
    found = [k for k in REGISTRY.values() if any(w in low for w in k.words)]
    if len(found) == 1:
        return found[0]
    found = [k for k in REGISTRY.values() if params and all(p in k.params for p in params)]
    if len(found) == 1:
        return found[0]
    raise HPError("Which kind of part is the house style '%s' for? Pass kind=%s"
                  % (house_style, " or ".join("'%s'" % k for k in REGISTRY)))


# --- commands for any part ----------------------------------------------------------------------

def set_part(name, **changes):
    """Change one parametric part (door or window). Size and position change the wall opening
    too; look values given here are this part's own and override its house style.
    See door_info / window_info for the values each kind has."""
    return _kind_for_object(name).module.set_part(name, **changes)


def reset_part(name):
    """Remove a part's own look values, so it follows its house style again."""
    return _kind_for_object(name).module.reset_part(name)


def part_info(name):
    """Everything about one parametric part: where it is, its house style and its values."""
    return _kind_for_object(name).module.info(name)


def set_style(house_style="Interior doors", kind=None, **params):
    """Change a house style, e.g. set_style("Interior doors", style="Panels") or
    set_style("Windows", casements=2, vertical_bars=1). Every part that follows it changes,
    except values a part has its own value for. kind ('door', 'window') is only needed for
    a new style whose name does not say what it is for."""
    k = _kind_for_style(house_style, kind, params)
    n = k.set_style(house_style, **params)
    return util.report(house_style=house_style, kind=k.kind, values=k.style_values(house_style),
                       parts=n, **{k.kind + "s": n})


def check(fix=None):
    """Find parts that no longer match their wall opening (for example after editing the
    modifier by hand). fix='wall' moves each part back to its opening; fix='door' (or
    fix='part') resizes the opening to the part."""
    if fix not in (None, "wall", "door", "part"):
        raise HPError("fix must be 'wall' or 'part'")
    issues = []
    for k in REGISTRY.values():
        issues += k.module.check_issues("door" if fix == "part" else fix)
    if fix:
        bpy.context.view_layer.update()
    return util.report(issues=issues)
