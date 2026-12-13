# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure in cm: between points, between objects, and an interactive two-click tool."""

import bpy
from mathutils import Vector

from . import furniture, util
from .util import HPError


def _point(p):
    if isinstance(p, str):
        o = util.obj(p)
        return o.matrix_world.translation.copy(), o.name
    if len(p) == 2:
        p = (p[0], p[1], 0.0)
    return Vector(util.cm(list(p))), None


def distance(a, b):
    """Distance in cm between two points [x, y, z] in cm (or object origins by name)."""
    pa, _ = _point(a)
    pb, _ = _point(b)
    d = pb - pa
    return util.report(distance_cm=util.to_cm(d.length), dx_cm=util.to_cm(abs(d.x)), dy_cm=util.to_cm(abs(d.y)),
                       dz_cm=util.to_cm(abs(d.z)))


def gap(a, b):
    """Free floor distance between two objects' footprints in cm (0 means they touch or overlap)."""
    return util.report(gap_cm=furniture.gap_cm(a, b), a=a, b=b)


def size(name):
    """Real size of an object in cm along its own axes (width, depth, height). A room name
    gives the room's inside width and depth along x and y (from its floor), to compare with
    the person's own measurements."""
    from . import naming as N
    floor = next((x for x in bpy.data.objects if x.get(N.P_KIND) == "floor" and x.get(N.P_ROOM) == name), None)
    if floor is not None and name not in bpy.data.objects:
        mw = floor.matrix_world
        pts = [mw @ v.co for v in floor.data.vertices]
        w = (max(p.x for p in pts) - min(p.x for p in pts)) * 100
        d = (max(p.y for p in pts) - min(p.y for p in pts)) * 100
        return util.report(room=name, floor=floor.name, size_cm=[round(w, 1), round(d, 1)],
                           note="inside width (x) and depth (y) of the room's floor")
    o = util.obj(name)
    if o.type != "MESH":
        raise HPError("'%s' has no geometry to measure" % name)
    xs = [v.co.x for v in o.data.vertices]
    ys = [v.co.y for v in o.data.vertices]
    zs = [v.co.z for v in o.data.vertices]
    s = o.matrix_world.to_scale()
    dims = [(max(a) - min(a)) * k * 100 for a, k in ((xs, s.x), (ys, s.y), (zs, s.z))]
    return util.report(object=o.name, size_cm=[round(x, 1) for x in dims])


# --- interactive tool --------------------------------------------------------------

_state = {"points": [], "hover": None, "result": None, "horizontal": None}

def _label(a, b):
    d = (b - a).length * 100
    flat = ((b - a).to_2d()).length * 100
    if abs(a.z - b.z) * 100 > 1.0:
        return "%.1f cm (along the floor %.1f cm)" % (d, flat), flat
    return "%.1f cm" % d, flat


def last_result():
    return _state["result"]


def _view_under_mouse(context, event):
    """The 3D view region under the mouse (window coordinates), with its view data."""
    for area in context.window.screen.areas:
        if area.type != "VIEW_3D":
            continue
        for region in area.regions:
            if region.type == "WINDOW" and region.x <= event.mouse_x < region.x + region.width \
                    and region.y <= event.mouse_y < region.y + region.height:
                return region, area.spaces.active.region_3d
    return None, None


def _raycast(context, event):
    from bpy_extras import view3d_utils
    region, rv3d = _view_under_mouse(context, event)
    if region is None:
        return None
    coord = (event.mouse_x - region.x, event.mouse_y - region.y)
    origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, coord)
    direction = view3d_utils.region_2d_to_vector_3d(region, rv3d, coord)
    if not rv3d.is_perspective:
        # orthographic views (plan camera) give an origin that can be inside or below the scene
        origin = origin - direction * 10000.0
    dg = context.evaluated_depsgraph_get()
    hit, loc, _normal, index, obj, _m = context.scene.ray_cast(dg, origin, direction)
    if not hit:
        return None
    # snap to the nearest corner of the hit face if it is close on screen
    try:
        ev = obj.evaluated_get(dg)
        me = ev.data
        poly = me.polygons[index]
        best, bestd = loc, 14.0
        for vi in poly.vertices:
            w = obj.matrix_world @ me.vertices[vi].co
            s = view3d_utils.location_3d_to_region_2d(region, rv3d, w)
            if s is not None:
                dd = (Vector(coord) - s).length
                if dd < bestd:
                    best, bestd = w, dd
        return best.copy()
    except (AttributeError, IndexError, ReferenceError):
        return loc.copy()


def _draw(_op, context):
    import blf
    import gpu
    from bpy_extras import view3d_utils
    from gpu_extras.batch import batch_for_shader
    pts = list(_state["points"])
    if _state["hover"] is not None and len(pts) < 2:
        pts.append(_state["hover"])
    region, rv3d = context.region, context.region_data
    scr = [view3d_utils.location_3d_to_region_2d(region, rv3d, p) for p in pts]
    scr = [s for s in scr if s is not None]
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    gpu.state.blend_set("ALPHA")
    gpu.state.line_width_set(2.0)
    gpu.state.point_size_set(8.0)
    shader.uniform_float("color", (1.0, 0.55, 0.1, 1.0))
    if len(scr) == 2:
        batch_for_shader(shader, "LINES", {"pos": [tuple(s) for s in scr]}).draw(shader)
    if scr:
        batch_for_shader(shader, "POINTS", {"pos": [tuple(s) for s in scr]}).draw(shader)
    if len(pts) == 2 and len(scr) == 2:
        text, _flat = _label(pts[0], pts[1])
        mid = (scr[0] + scr[1]) / 2
        font = 0
        blf.size(font, 22)
        blf.color(font, 1, 1, 1, 1)
        blf.position(font, mid.x + 10, mid.y + 10, 0)
        blf.draw(font, text)
    gpu.state.blend_set("NONE")


class HP_OT_measure_tool(bpy.types.Operator):
    """Click two points to measure the distance in cm. Esc or right click to stop"""
    bl_idname = "home_planner.measure_tool"
    bl_label = "Measure"
    bl_options = {"REGISTER"}

    _handle = None

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D"

    def invoke(self, context, event):
        _state.update(points=[], hover=None)
        self._handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (self, context), "WINDOW", "POST_PIXEL")
        context.window_manager.modal_handler_add(self)
        context.workspace.status_text_set("Measure: click two points (corners snap). Esc / right click: done")
        return {"RUNNING_MODAL"}

    def _finish(self, context):
        if self._handle:
            bpy.types.SpaceView3D.draw_handler_remove(self._handle, "WINDOW")
            self._handle = None
        context.workspace.status_text_set(None)
        for a in context.window.screen.areas:
            a.tag_redraw()

    def modal(self, context, event):
        try:
            return self._modal(context, event)
        except Exception as e:  # never leave a half-finished tool on screen
            self._finish(context)
            self.report({"WARNING"}, "Measuring stopped: %s" % e)
            return {"CANCELLED"}

    def _modal(self, context, event):
        if context.area:
            context.area.tag_redraw()
        if event.type in {"MIDDLEMOUSE", "WHEELUPMOUSE", "WHEELDOWNMOUSE"} or \
                (event.type in {"LEFTMOUSE"} and event.alt):
            return {"PASS_THROUGH"}
        if event.type == "MOUSEMOVE":
            _state["hover"] = _raycast(context, event)
        elif event.type == "LEFTMOUSE" and event.value == "PRESS":
            p = _raycast(context, event)
            if p is None:
                return {"RUNNING_MODAL"}
            if len(_state["points"]) >= 2:
                _state["points"] = []
            _state["points"].append(p)
            if len(_state["points"]) == 2:
                a, b = _state["points"]
                text, flat = _label(a, b)
                _state["result"] = round((b - a).length * 100, 1)
                _state["horizontal"] = round(flat, 1)
                context.scene["hp_last_measure_cm"] = _state["result"]
                context.scene["hp_last_measure_floor_cm"] = _state["horizontal"]
                self.report({"INFO"}, text)
        elif event.type in {"RIGHTMOUSE", "ESC"} and event.value == "PRESS":
            self._finish(context)
            return {"FINISHED"}
        return {"RUNNING_MODAL"}


classes = (HP_OT_measure_tool,)
