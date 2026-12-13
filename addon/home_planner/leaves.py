"""Open and close hand-built doors: a wardrobe door, a cupboard front, a room door someone
modelled themselves. Home Planner's own doors and wardrobes have an Open slider in their
GN modifier; this is for plain mesh leaves.

A leaf turns on a hinge at one of its vertical edges, or slides along its width. The rest
position is kept in hp_leaf (relative to the parent), so a closed leaf is exactly where it
was. Objects named '<leaf> · <something>' (a knob, a handle) go along with it.
"""

import math

import bpy
from mathutils import Matrix, Vector

from . import naming as N
from . import util
from .util import HPError

P_LEAF = N.P_LEAF
P_OPEN = N.P_LEAF_OPEN
SLIDE_WORDS = ("skjut", "sliding", "slide")
DOOR_WORDS = ("dörr", "door", "lucka", "front", "leaf")
NOT_WORDS = ("foder", "karm", "profil", "glas", "fönster", "window", "frame", "tröskel", "list", "skena", "rail",
             "casing", "trim", "handtag", "handle", "knopp", "knob")
MAX_DEG = 95.0


def _local_box(o):
    pts = [Vector(c) for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def looks_like_leaf(o, asked=False):
    """A thin, upright mesh panel, not one of ours. On its own (for the panel) it must also be
    called a door, so side panels, frames and pictures don't count; once open_leaf was used
    on it (asked=True), any such panel does."""
    if o is None or o.type != "MESH":
        return False
    if o.get(P_LEAF):
        return True
    if any(k in o for k in ("hp_door", "hp_wardrobe", "hp_sliding_doors", "hp_cabinet", "hp_wall",
                            "hp_kind", "hp_obstacle", "hp_wall_surface")):
        return False
    d = o.dimensions
    thin, wide = sorted((d.x, d.y))
    if not (thin <= 0.06 and 0.15 <= wide <= 1.3 and 0.2 <= d.z <= 2.6):
        return False
    if asked:
        return True
    n = o.name.lower()
    return any(w in n for w in DOOR_WORDS) and not any(w in n for w in NOT_WORDS)


def _companions(o):
    pre = o.name + " · "
    return [x for x in bpy.data.objects if x.name.startswith(pre) and x is not o and x.parent is not o]


def _config(o):
    c = util.get_json(o, P_LEAF)
    if c:
        return c
    slide = any(w in o.name.lower() for w in SLIDE_WORDS)
    hinge, swing = "left", 1
    knob = _knob_local(o)
    if knob is not None:
        # the hinge is on the other edge from the knob, and the door opens towards the knob's face
        lo, hi = _local_box(o)
        w = 0 if hi.x - lo.x >= hi.y - lo.y else 1
        hinge = "right" if knob[w] < (lo[w] + hi[w]) / 2 else "left"
        swing = 1 if knob[1 - w] > (lo[1 - w] + hi[1 - w]) / 2 else -1
    return {"kind": "slide" if slide else "hinge", "hinge": hinge, "swing": swing, "max_deg": MAX_DEG}


def _knob_local(o):
    """The centre of the leaf's knob or handle (an object named '<leaf> · ...'), in the leaf's space."""
    for x in _companions(o):
        n = x.name.lower()
        if any(w in n for w in ("knopp", "knob", "handtag", "handle", "grepp", "pull")):
            lo, hi = _local_box(x)
            c = x.matrix_basis @ ((lo + hi) / 2)
            if x.parent is not o.parent:            # different parents: go through the world
                pw = x.parent.matrix_world if x.parent else Matrix.Identity(4)
                ow = o.parent.matrix_world if o.parent else Matrix.Identity(4)
                c = ow.inverted() @ (pw @ c)
            return o.matrix_basis.inverted() @ c
    return None


def _delta(o, c, amount):
    """The move, in the parent's space, from the rest position to `amount` open."""
    lo, hi = _local_box(o)
    size = hi - lo
    w = 0 if size.x >= size.y else 1           # the width axis; the other is the thickness
    t = 1 - w
    left = c["hinge"] == "left"
    rest = Matrix(c["rest"])
    if c["kind"] == "slide":
        step = Vector((0, 0, 0))
        step[w] = (-1 if left else 1) * size[w] * amount
        return rest.to_3x3() @ step, None
    pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, 0))
    pivot[w] = lo[w] if left else hi[w]
    pivot[t] = hi[t] if c["swing"] > 0 else lo[t]
    free = Vector((0, 0, 0))
    free[w] = 1 if left else -1                 # from the hinge to the free edge
    swing = Vector((0, 0, 0))
    swing[t] = c["swing"]
    sign = 1 if Vector((0, 0, 1)).cross(free).dot(swing) > 0 else -1
    angle = math.radians(c["max_deg"]) * amount * sign
    return rest @ pivot, (rest.to_3x3() @ Vector((0, 0, 1))).normalized(), angle


def _apply(o, c, amount):
    rest = Matrix(c["rest"])
    d = _delta(o, c, amount)
    if c["kind"] == "slide":
        move = Matrix.Translation(d[0])
    else:
        p, axis, angle = d
        move = Matrix.Translation(p) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Translation(-p)
    o.matrix_basis = move @ rest
    pw = o.parent.matrix_world if o.parent else Matrix.Identity(4)
    move_w = pw @ move @ pw.inverted()
    for x, r in zip(_companions(o), c.get("with_rest", [])):
        xpw = x.parent.matrix_world if x.parent else Matrix.Identity(4)
        x.matrix_world = move_w @ (xpw @ Matrix(r))


def leaf_info(name):
    o = util.obj(name)
    if not looks_like_leaf(o, asked=True):
        raise HPError("'%s' does not look like a door leaf (a thin upright panel)" % name)
    c = _config(o)
    return util.report(leaf=o.name, kind=c["kind"], hinge=c["hinge"], swing=c["swing"],
                       max_deg=c["max_deg"], open=round(_amount(o), 3),
                       goes_along=[x.name for x in _companions(o)])


def open_leaf(name, amount=None, kind=None, hinge=None, swing=None, max_deg=None):
    """Open a hand-built door leaf. amount: 0 closed … 1 open (max_deg on a hinge, its own
    width when sliding). kind 'hinge' or 'slide'; hinge 'left' or 'right' (along the leaf's
    width); swing +1 or -1 (which face it opens towards). Unset values are kept."""
    o = util.obj(name)
    if not looks_like_leaf(o, asked=True):
        raise HPError("'%s' does not look like a door leaf (a thin upright panel)" % name)
    c = _config(o)
    if kind is not None:
        if kind not in ("hinge", "slide"):
            raise HPError("kind is 'hinge' or 'slide'")
        c["kind"] = kind
    if hinge is not None:
        if hinge not in ("left", "right"):
            raise HPError("hinge is 'left' or 'right'")
        c["hinge"] = hinge
    if swing is not None:
        c["swing"] = 1 if swing > 0 else -1
    if max_deg is not None:
        c["max_deg"] = max(1.0, min(180.0, float(max_deg)))
    a = _amount(o) if amount is None else max(0.0, min(1.0, float(amount)))
    if "rest" not in c:
        c["rest"] = [list(r) for r in o.matrix_basis]
        c["with_rest"] = [[list(r) for r in x.matrix_basis] for x in _companions(o)]
    _apply(o, c, a)
    if a <= 0.0:          # closed: forget the rest, so the leaf can be moved freely again
        c.pop("rest", None)
        c.pop("with_rest", None)
    util.set_json(o, P_LEAF, c)
    _set_quiet(o, a)
    return leaf_info(o.name)


_QUIET = [False]


def _amount(o):
    # a registered property: Blender 5 keeps it apart from o["..."]
    return float(getattr(o, P_OPEN, 0.0))


def _set_quiet(o, a):
    if abs(_amount(o) - a) < 1e-9:
        return
    _QUIET[0] = True
    try:
        setattr(o, P_OPEN, a)
    finally:
        _QUIET[0] = False


def _slider(self, context):
    if _QUIET[0]:
        return
    try:
        open_leaf(self.name, _amount(self))
    except HPError:
        pass


def register_props():
    from bpy.props import FloatProperty
    bpy.types.Object.hp_leaf_open = FloatProperty(
        name="Open", description="0 closed, 1 fully open", min=0.0, max=1.0, default=0.0,
        subtype="FACTOR", update=_slider)


def unregister_props():
    if hasattr(bpy.types.Object, "hp_leaf_open"):
        del bpy.types.Object.hp_leaf_open
