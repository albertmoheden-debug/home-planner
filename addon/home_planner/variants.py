# SPDX-License-Identifier: GPL-3.0-or-later
"""Variant selectors: an empty with a named list chooses which option collection is shown.

This is the method used in hand-built house files: the empty holds an integer property
('Variant') with named items, and every object in option collection '<n> · <label>' has
drivers on hide_viewport/hide_render with the expression 'v != n'. Existing selectors that
use another property name (e.g. 'Layout') are recognised too.
"""

import bpy

from . import util
from . import naming as N
from .util import HPError


def _prop_of(o):
    if o.type != "EMPTY":
        return None
    p = o.get(N.P_VARIANT_PROP)
    if p and p in o:
        return p
    for key in o.keys():
        if key.startswith("hp_") or not isinstance(o.get(key), int):
            continue
        try:
            ui = o.id_properties_ui(key).as_dict()
        except TypeError:
            continue
        if ui.get("items"):
            return key
    return None


def is_selector(o):
    return _prop_of(o) is not None


def _items(o, prop):
    ui = o.id_properties_ui(prop).as_dict()
    items = ui.get("items") or []
    return [(int(it[0]), it[1]) for it in items]


def _find(selector):
    o = bpy.data.objects.get(selector)
    if o is None:
        cands = [x for x in bpy.data.objects if is_selector(x) and selector.lower() in x.name.lower()]
        if len(cands) == 1:
            o = cands[0]
    if o is None or not is_selector(o):
        raise HPError("No variant selector called '%s'" % selector)
    return o


def selectors():
    out = []
    for o in bpy.data.objects:
        p = _prop_of(o)
        if p:
            items = _items(o, p)
            cur = o[p]
            out.append({"selector": o.name, "property": p, "current": cur,
                        "current_label": dict(items).get(cur, str(cur)),
                        "options": [{"index": i, "label": l} for i, l in items]})
    return out


def _option_root(o):
    for c in bpy.data.collections:
        if o.name in c.objects and c.get("hp_selector") == o.name:
            return c
    return None


def create_selector(label, room, options, location_cm=(0.0, 0.0, 220.0)):
    """Create a selector with named options, e.g. create_selector('Wardrobes', 'Bedroom',
    ['Current', 'Sliding doors', 'Hinged doors']). Option collections are made empty; put
    objects in them with add_to_option."""
    if not options:
        raise HPError("A selector needs at least one option")
    name = N.selector_name(label, room)
    if name in bpy.data.objects:
        raise HPError("Selector '%s' already exists" % name)
    root = util.group_collection("Variants", room) if room else util.get_collection("Variants", util.top(N.WIP))
    coll = util.get_collection(N.join(label, room or ""), root)
    coll["hp_selector"] = name
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "SPHERE"
    e.empty_display_size = 0.15
    e.location = util.cm(list(location_cm))
    e.hide_render = True
    coll.objects.link(e)
    e[N.P_KIND] = "selector"
    e[N.P_VARIANT_PROP] = N.VARIANT_PROP
    e[N.VARIANT_PROP] = 0
    _set_items(e, N.VARIANT_PROP, list(options))
    for i, opt in enumerate(options):
        util.get_collection(N.option_collection(i, opt), coll)
    return util.report(selector=e.name, options=[N.option_collection(i, o) for i, o in enumerate(options)])


def _set_items(e, prop, labels):
    items = [(str(i), N.option_collection(i, l), "", 0, i) for i, l in enumerate(labels)]
    e.id_properties_ui(prop).update(min=0, max=len(labels) - 1, default=0, description="Choose a variant",
                                    items=items)


def _option_collections(e):
    root = _option_root(e)
    found = {}
    cols = root.children if root else []
    for c in cols:
        idx, _ = N.parse_option_collection(c.name)
        if idx is not None:
            found[idx] = c
    return found


def add_option(selector, label):
    e = _find(selector)
    p = _prop_of(e)
    items = _items(e, p)
    labels = [N.parse_option_collection(l)[1] for _, l in items] + [label]
    _set_items(e, p, labels)
    root = _option_root(e)
    if root:
        util.get_collection(N.option_collection(len(labels) - 1, label), root)
    return util.report(selector=e.name, index=len(labels) - 1)


def add_to_option(selector, option, objects):
    """Move objects into a variant option (by index or label) and wire their visibility."""
    e = _find(selector)
    idx = _index(e, option)
    cols = _option_collections(e)
    if idx not in cols:
        raise HPError("Selector '%s' has no option collection for %s" % (e.name, option))
    for n in objects:
        util.move_to_collection(util.obj(n), cols[idx])
    sync(e.name)
    return util.report(selector=e.name, option=idx, objects=list(objects))


def _index(e, option):
    p = _prop_of(e)
    items = _items(e, p)
    if isinstance(option, int):
        if option not in dict(items):
            raise HPError("Option %d does not exist on '%s'" % (option, e.name))
        return option
    want = str(option).strip().lower()
    for i, l in items:
        if l.lower() == want or N.parse_option_collection(l)[1].lower() == want:
            return i
    for i, l in items:
        if want in l.lower():
            return i
    raise HPError("Option '%s' not found on '%s'. Options: %s" % (option, e.name, [l for _, l in items]))


def _drive(o, e, prop, i):
    for path in ("hide_viewport", "hide_render"):
        try:
            o.driver_remove(path)
        except TypeError:
            pass
        dr = o.driver_add(path).driver
        dr.type = "SCRIPTED"
        v = dr.variables.new()
        v.name = "v"
        v.targets[0].id = e
        v.targets[0].data_path = '["%s"]' % prop
        dr.expression = "v != %d" % i


def sync(selector):
    """(Re)wire drivers for every object in the selector's option collections."""
    e = _find(selector)
    p = _prop_of(e)
    n = 0
    for i, c in _option_collections(e).items():
        for o in c.all_objects:
            if o is e:
                continue
            _drive(o, e, p, i)
            n += 1
    e.update_tag()
    bpy.context.view_layer.update()
    return util.report(selector=e.name, wired_objects=n)


def set_variant(selector, option):
    """Show one option: set_variant('Selector · Wardrobes · Bedroom', 'Sliding doors') or an index."""
    e = _find(selector)
    p = _prop_of(e)
    i = _index(e, option)
    e[p] = i
    e.update_tag()
    for o in bpy.data.objects:
        ad = o.animation_data
        if ad and any(any(t.id == e for v in d.driver.variables for t in v.targets) for d in ad.drivers):
            o.update_tag()
    bpy.context.view_layer.update()
    return util.report(selector=e.name, current=i, label=dict(_items(e, p))[i])
