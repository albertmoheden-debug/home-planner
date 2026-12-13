# SPDX-License-Identifier: GPL-3.0-or-later
"""A small builder for Geometry Nodes trees, and access to a Nodes modifier's inputs by name.

Node groups are built from this code when they are first needed (never shipped as .blend
files), so they always match the Blender version in use and every change is plain code.
"""

import math

import bpy


# --- modifier inputs by name (Blender 5.3 'properties.inputs', older: ID properties) --------

def _ids(ng):
    return {i.name: i.identifier for i in ng.interface.items_tree
            if i.item_type == "SOCKET" and i.in_out == "INPUT"}


def ensure_group(name, build_fn, build_no):
    """The node group called name, built by build_fn. A group from an older build of the add-on
    (no 'hp_build' or a lower one) is rebuilt, and every Nodes modifier using it moves to the new
    one with its input values kept, so saved houses get the improvements too."""
    old = bpy.data.node_groups.get(name)
    if old is not None and old.get("hp_build", 0) >= build_no:
        return old
    saved = []
    if old is not None:
        names = [n for n in _ids(old) if n != "Geometry"]
        for o in bpy.data.objects:
            for m in o.modifiers:
                if m.type == "NODES" and m.node_group == old:
                    vals = {}
                    for n in names:
                        try:
                            vals[n] = get_input(m, n)
                        except (KeyError, AttributeError, TypeError):
                            pass
                    saved.append((o, m, vals))
        old.name = name + " (old)"
    new = build_fn()
    new["hp_build"] = build_no
    for o, m, vals in saved:
        m.node_group = new
        for n, v in vals.items():
            try:
                set_input(m, n, v)
            except (KeyError, AttributeError, TypeError, ValueError):
                pass
        o.update_tag()
    if old is not None:
        bpy.data.node_groups.remove(old)
    return new


def get_input(mod, name):
    ident = _ids(mod.node_group)[name]
    props = getattr(mod, "properties", None)
    if props is not None and hasattr(props, "inputs"):
        return getattr(props.inputs, ident).value
    return mod[ident]


def set_input(mod, name, value):
    ident = _ids(mod.node_group)[name]
    props = getattr(mod, "properties", None)
    if props is not None and hasattr(props, "inputs"):
        getattr(props.inputs, ident).value = value
    else:
        mod[ident] = value


def input_item(mod, name):
    """The RNA item to draw in a panel: layout.prop(item, "value") (Blender 5.3+), else None."""
    props = getattr(mod, "properties", None)
    if props is not None and hasattr(props, "inputs"):
        return getattr(props.inputs, _ids(mod.node_group)[name])
    return None


def input_names(ng):
    return list(_ids(ng))


# --- builder ---------------------------------------------------------------------------------

class Tree:
    """Write node trees as expressions: t.add(a, b), t.box(size, location), t.join(...)."""

    def __init__(self, name):
        old = bpy.data.node_groups.get(name)
        if old is not None:
            bpy.data.node_groups.remove(old)
        self.ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
        if hasattr(self.ng, "is_modifier"):
            self.ng.is_modifier = True
        self.n = self.ng.nodes
        self.l = self.ng.links
        self.gi = self.n.new("NodeGroupInput")
        self.go = self.n.new("NodeGroupOutput")
        self.ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        self._x = 0

    def _node(self, kind):
        nd = self.n.new(kind)
        self._x += 1
        nd.location = (200 * (self._x % 12), -160 * (self._x // 12))
        return nd

    # inputs
    def input(self, name, kind, default=None, lo=None, hi=None, subtype=None, desc=""):
        s = self.ng.interface.new_socket(name, in_out="INPUT", socket_type=kind)
        if subtype:
            try:
                s.subtype = subtype
            except (AttributeError, TypeError):
                pass
        if default is not None and kind != "NodeSocketMenu":
            s.default_value = default
        if lo is not None:
            s.min_value = lo
        if hi is not None:
            s.max_value = hi
        if desc:
            s.description = desc
        return name

    def i(self, name):
        return self.gi.outputs[name]

    def _set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.l.new(v, sock)
        elif isinstance(v, str):
            self.l.new(self.i(v), sock)
        else:
            sock.default_value = v

    # maths
    def math(self, op, a, b=0.0, c=None):
        nd = self._node("ShaderNodeMath")
        nd.operation = op
        self._set(nd.inputs[0], a)
        self._set(nd.inputs[1], b)
        if c is not None:
            self._set(nd.inputs[2], c)
        return nd.outputs[0]

    def add(self, *xs):
        out = xs[0]
        for x in xs[1:]:
            out = self.math("ADD", out, x)
        return out

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, *xs):
        out = xs[0]
        for x in xs[1:]:
            out = self.math("MULTIPLY", out, x)
        return out

    def div(self, a, b):
        return self.math("DIVIDE", a, b)

    def xyz(self, x, y, z):
        nd = self._node("ShaderNodeCombineXYZ")
        for k, v in enumerate((x, y, z)):
            self._set(nd.inputs[k], v)
        return nd.outputs[0]

    def fswitch(self, cond, if_false, if_true):
        nd = self._node("GeometryNodeSwitch")
        nd.input_type = "FLOAT"
        self._set(nd.inputs["Switch"], cond)
        self._set(nd.inputs["False"], if_false)
        self._set(nd.inputs["True"], if_true)
        return nd.outputs[0]

    def sign(self, cond):
        """+1 when cond is true, -1 when false."""
        return self.fswitch(cond, -1.0, 1.0)

    # geometry
    def box(self, size, loc=(0.0, 0.0, 0.0)):
        c = self._node("GeometryNodeMeshCube")
        self._set(c.inputs["Size"], self.xyz(*size))
        return self.move(c.outputs["Mesh"], loc)

    def move(self, geo, loc=(0.0, 0.0, 0.0), rot_z=None, scale=None):
        t = self._node("GeometryNodeTransform")
        self._set(t.inputs["Geometry"], geo)
        self._set(t.inputs["Translation"], self.xyz(*loc))
        if rot_z is not None:
            e = self._node("FunctionNodeEulerToRotation")
            self._set(e.inputs[0], self.xyz(0.0, 0.0, rot_z))
            self._set(t.inputs["Rotation"], e.outputs[0])
        if scale is not None:
            self._set(t.inputs["Scale"], self.xyz(*scale))
        return t.outputs[0]

    def call(self, group, **inputs):
        """Use another node group as one node; inputs by socket name (spaces as underscores)."""
        nd = self._node("GeometryNodeGroup")
        nd.node_tree = group
        for k, v in inputs.items():
            self._set(nd.inputs[k.replace("_", " ")], v)
        return nd.outputs[0]

    def vscale(self, vec, factor):
        nd = self._node("ShaderNodeVectorMath")
        nd.operation = "SCALE"
        self._set(nd.inputs[0], vec)
        self._set(nd.inputs["Scale"], factor)
        return nd.outputs["Vector"]

    def offset_points(self, geo, offset):
        nd = self._node("GeometryNodeSetPosition")
        self._set(nd.inputs["Geometry"], geo)
        self._set(nd.inputs["Offset"], offset)
        return nd.outputs["Geometry"]

    def attribute(self, name, data_type="FLOAT_VECTOR"):
        """A named attribute of the input geometry, read as a field."""
        nd = self._node("GeometryNodeInputNamedAttribute")
        nd.data_type = data_type
        nd.inputs["Name"].default_value = name
        return nd.outputs["Attribute"]

    def extrude(self, geo, mode, offset, scale, individual=False):
        """Extrude Mesh: mode 'EDGES' or 'FACES'; offset is a vector (or a field), scale a float."""
        nd = self._node("GeometryNodeExtrudeMesh")
        nd.mode = mode
        self._set(nd.inputs["Mesh"], geo)
        self._set(nd.inputs["Offset"], offset if isinstance(offset, bpy.types.NodeSocket) else self.xyz(*offset))
        self._set(nd.inputs["Offset Scale"], scale)
        if "Individual" in nd.inputs:
            nd.inputs["Individual"].default_value = individual
        return nd.outputs["Mesh"]

    def group_input_geometry(self):
        """The modifier's own geometry (adds a Geometry input as the first socket)."""
        s = self.ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        self.ng.interface.move(s, 0)
        return self.gi.outputs["Geometry"]

    def join(self, *geos):
        j = self._node("GeometryNodeJoinGeometry")
        for g in geos:
            self.l.new(g, j.inputs[0])
        return j.outputs[0]

    def material(self, geo, mat):
        m = self._node("GeometryNodeSetMaterial")
        self._set(m.inputs["Geometry"], geo)
        self._set(m.inputs["Material"], mat)
        return m.outputs[0]

    def gswitch(self, cond, if_false, if_true):
        nd = self._node("GeometryNodeSwitch")
        nd.input_type = "GEOMETRY"
        self._set(nd.inputs["Switch"], cond)
        self._set(nd.inputs["False"], if_false)
        self._set(nd.inputs["True"], if_true)
        return nd.outputs[0]

    def menu_index(self, menu_input, labels):
        """One dropdown (group input menu_input) with these labels; returns the chosen index.
        Use a single menu switch per dropdown: several switches on one input confuse Blender."""
        nd = self._node("GeometryNodeMenuSwitch")
        nd.data_type = "INT"
        nd.enum_items.clear()
        for label in labels:
            nd.enum_items.new(label)
        self.l.new(self.i(menu_input), nd.inputs["Menu"])
        for k, label in enumerate(labels):
            nd.inputs[label].default_value = k
        return nd.outputs[0]

    def is_index(self, index, k):
        return self.math("COMPARE", index, float(k), 0.1)

    def pick(self, index, geos):
        """Geometry geos[index] (index from menu_index)."""
        out = geos[0]
        for k, g in enumerate(geos[1:], start=1):
            out = self.gswitch(self.is_index(index, k), out, g)
        return out

    def stack(self, count, size, start, step, bevel_face=None, bevel_scale=0.8):
        """count boxes of size, the first centred at start, each next one moved by step.
        bevel_face ('+y', '-y', ...) shrinks that face by bevel_scale, so the box gets sloping
        sides (a raised door panel that shows in solid view too)."""
        line = self._node("GeometryNodeMeshLine")
        line.mode = "OFFSET"
        self._set(line.inputs["Count"], count)
        self._set(line.inputs["Start Location"], self.xyz(*start))
        self._set(line.inputs["Offset"], self.xyz(*step))
        cube = self._node("GeometryNodeMeshCube")
        self._set(cube.inputs["Size"], self.xyz(*size))
        shape = cube.outputs[0]
        if bevel_face:
            normal = self._node("GeometryNodeInputNormal")
            sep = self._node("ShaderNodeSeparateXYZ")
            self.l.new(normal.outputs[0], sep.inputs[0])
            axis = sep.outputs["XYZ".index(bevel_face[1].upper())]
            facing = self.math("MULTIPLY", axis, -1.0 if bevel_face[0] == "-" else 1.0)
            sel = self.math("GREATER_THAN", facing, 0.5)
            sc = self._node("GeometryNodeScaleElements")
            sc.domain = "FACE"
            self.l.new(shape, sc.inputs["Geometry"])
            self.l.new(sel, sc.inputs["Selection"])
            self._set(sc.inputs["Scale"], bevel_scale)
            shape = sc.outputs[0]
        inst = self._node("GeometryNodeInstanceOnPoints")
        self.l.new(line.outputs[0], inst.inputs["Points"])
        self.l.new(shape, inst.inputs["Instance"])
        real = self._node("GeometryNodeRealizeInstances")
        self.l.new(inst.outputs[0], real.inputs[0])
        return real.outputs[0]

    def output(self, geo):
        self.l.new(geo, self.go.inputs[0])
        return self.ng


def radians(deg):
    return math.radians(deg)
