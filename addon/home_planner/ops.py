# SPDX-License-Identifier: GPL-3.0-or-later
"""Operators behind the panel. They call the same functions as the AI does (api.py)."""

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty

from . import api, furniture, groups, surfaces, util, variants
from . import naming as N
from .util import HPError


def _run(op, fn, *a, **kw):
    try:
        res = fn(*a, **kw)
    except HPError as e:
        op.report({"WARNING"}, str(e))
        return {"CANCELLED"}
    return res


def _view3d_override(context):
    area = context.area if context.area and context.area.type == "VIEW_3D" else None
    if area is None:
        for a in context.window.screen.areas:
            if a.type == "VIEW_3D":
                area = a
                break
    if area is None:
        return None
    region = next((r for r in area.regions if r.type == "WINDOW"), None)
    return {"area": area, "region": region, "space_data": area.spaces.active}


def looking_through(context, name=None):
    """True when a 3D view looks through the scene camera (and it is called name, if given)."""
    cam = context.scene.camera
    if cam is None or (name and cam.name != name):
        return False
    ov = _view3d_override(context)
    return ov is not None and ov["space_data"].region_3d.view_perspective == "CAMERA"


class HP_OT_view_camera(bpy.types.Operator):
    """Look through this camera. Click it again to look around freely"""
    bl_idname = "home_planner.view_camera"
    bl_label = "View Camera"
    name: StringProperty()

    def execute(self, context):
        if looking_through(context, self.name):
            r = _run(self, api.leave_camera)
        else:
            r = _run(self, api.view_camera, self.name)
        return r if isinstance(r, set) else {"FINISHED"}


class HP_OT_walk(bpy.types.Operator):
    """Walk around with W A S D and the mouse. Tab toggles gravity, Esc stops"""
    bl_idname = "home_planner.walk"
    bl_label = "Walk"

    def execute(self, context):
        ov = _view3d_override(context)
        if ov is None:
            self.report({"WARNING"}, "Open a 3D view first")
            return {"CANCELLED"}
        r3d = ov["space_data"].region_3d
        if r3d.view_perspective == "CAMERA":
            r3d.view_perspective = "PERSP"
        with context.temp_override(**ov):
            bpy.ops.view3d.walk("INVOKE_DEFAULT")
        return {"FINISHED"}


class HP_OT_shading(bpy.types.Operator):
    """Switch every 3D view between the fast views"""
    bl_idname = "home_planner.shading"
    bl_label = "Shading"
    mode: EnumProperty(items=[("SOLID", "Fast", "Solid colours, fastest"),
                              ("MATERIAL", "Materials", "Material preview, still fast")])

    def execute(self, context):
        for a in context.window.screen.areas:
            if a.type == "VIEW_3D":
                a.spaces.active.shading.type = self.mode
                if self.mode == "SOLID":
                    a.spaces.active.shading.color_type = "MATERIAL"
        return {"FINISHED"}


class HP_OT_render(bpy.types.Operator):
    """Render a finished picture with Cycles from the active camera, with the same settings the
    AI uses for its pictures (GPU, 256 samples, denoised). The brightness is measured on a quick
    test render first, so the picture is neither dark nor burnt out"""
    bl_idname = "home_planner.render"
    bl_label = "Render with Cycles"

    def execute(self, context):
        import tempfile
        from . import shots
        sc = context.scene
        if sc.camera is None:
            self.report({"WARNING"}, "Choose a camera first")
            return {"CANCELLED"}
        if not api._has_light():
            api.setup_lighting()
        try:
            ev, _ = shots.measure_exposure(sc, tempfile.gettempdir())
        except Exception as e:  # keep the slider's brightness rather than not rendering at all
            self.report({"WARNING"}, "Could not measure the brightness: %s" % e)
            ev = None
        shots._quality(sc, 256, False)
        if ev is not None:
            _render_exposure(sc, ev + sc.hp_render_brighter)
        bpy.ops.render.render("INVOKE_DEFAULT")
        return {"FINISHED"}


_RENDER_KEEP = {}


def _render_exposure(sc, ev):
    """Use `ev` for this render only; the view keeps its own brightness."""
    if not _RENDER_KEEP:
        _RENDER_KEEP["ev"] = sc.view_settings.exposure
        _RENDER_KEEP["scene"] = sc.name
        for h in (bpy.app.handlers.render_complete, bpy.app.handlers.render_cancel):
            if _render_done not in h:
                h.append(_render_done)
    sc.view_settings.exposure = ev


def _render_done(*_args):
    for h in (bpy.app.handlers.render_complete, bpy.app.handlers.render_cancel):
        if _render_done in h:
            h.remove(_render_done)
    sc = bpy.data.scenes.get(_RENDER_KEEP.get("scene", ""))
    if sc is not None:
        sc.view_settings.exposure = _RENDER_KEEP["ev"]
    _RENDER_KEEP.clear()


def _surface_items(self, context):
    global _SURF_CACHE
    reg = {s["surface"]: s for s in surfaces.surfaces()}
    s = reg.get(self.surface)
    _SURF_CACHE = [(m, m.replace("MAT ", ""), "") for m in (s["options"] if s else [])] or [("", "-", "")]
    return _SURF_CACHE


_SURF_CACHE = []


class HP_OT_set_surface(bpy.types.Operator):
    """Choose the material for this surface"""
    bl_idname = "home_planner.set_surface"
    bl_label = "Material"
    bl_property = "option"
    bl_options = {"REGISTER", "UNDO"}
    surface: StringProperty()
    option: EnumProperty(items=_surface_items)

    def execute(self, context):
        r = _run(self, surfaces.set_surface, self.surface, self.option)
        return r if isinstance(r, set) else {"FINISHED"}


class HP_OT_set_variant(bpy.types.Operator):
    """Show this variant"""
    bl_idname = "home_planner.set_variant"
    bl_label = "Variant"
    bl_options = {"REGISTER", "UNDO"}
    selector: StringProperty()
    index: IntProperty()

    def execute(self, context):
        r = _run(self, variants.set_variant, self.selector, self.index)
        return r if isinstance(r, set) else {"FINISHED"}


class HP_OT_show_category(bpy.types.Operator):
    """Show or hide this kind of thing in every room"""
    bl_idname = "home_planner.show_category"
    bl_label = "Show Category"
    category: StringProperty()
    visible: BoolProperty(default=True)

    def execute(self, context):
        r = _run(self, groups.show, self.category, self.visible)
        return r if isinstance(r, set) else {"FINISHED"}


def _take_piece(context):
    """The piece under the active object, movable from now on, selected with its parts."""
    p = furniture.piece(context.active_object)
    if p is None:
        return None
    if not furniture.movable(p):
        furniture.make_movable(p)
    for o in context.selected_objects:
        o.select_set(False)
    for o in [p] + list(p.children_recursive):
        if o.visible_get():
            o.select_set(True)
    context.view_layer.objects.active = p
    return p


class HP_OT_move(bpy.types.Operator):
    """Move the clicked furniture on the floor (like G, but only sideways)"""
    bl_idname = "home_planner.move"
    bl_label = "Move"
    axis: EnumProperty(items=[("XY", "Free", ""), ("X", "Along its width", ""), ("Y", "Along its depth", "")])
    drag: BoolProperty(default=False, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return furniture.piece(context.active_object) is not None

    def invoke(self, context, event):
        return self.execute(context)

    def execute(self, context):
        ov = _view3d_override(context)
        if ov is None or _take_piece(context) is None:
            return {"CANCELLED"}
        if self.axis == "XY":
            kw = dict(constraint_axis=(True, True, False), orient_type="GLOBAL")
        else:
            kw = dict(constraint_axis=(self.axis == "X", self.axis == "Y", False), orient_type="LOCAL")
        with context.temp_override(**ov):
            bpy.ops.transform.translate("INVOKE_DEFAULT", release_confirm=self.drag, **kw)
        return {"FINISHED"}


class HP_OT_rotate(bpy.types.Operator):
    """Turn the clicked furniture around its vertical axis (like R Z)"""
    bl_idname = "home_planner.rotate"
    bl_label = "Turn"
    drag: BoolProperty(default=False, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return furniture.piece(context.active_object) is not None

    def invoke(self, context, event):
        return self.execute(context)

    def execute(self, context):
        ov = _view3d_override(context)
        if ov is None or _take_piece(context) is None:
            return {"CANCELLED"}
        with context.temp_override(**ov):
            bpy.ops.transform.rotate("INVOKE_DEFAULT", orient_axis="Z", orient_type="GLOBAL",
                                     constraint_axis=(False, False, True), release_confirm=self.drag)
        return {"FINISHED"}



class HP_OT_turn(bpy.types.Operator):
    """Turn the selected furniture by a fixed angle"""
    bl_idname = "home_planner.turn"
    bl_label = "Turn by"
    bl_options = {"REGISTER", "UNDO"}
    degrees: IntProperty(default=90)

    @classmethod
    def poll(cls, context):
        return furniture.piece(context.active_object) is not None

    def execute(self, context):
        p = _take_piece(context)
        r = _run(self, furniture.move_furniture, p.name, turn_deg=self.degrees,
                 allow_collision=True)
        return r if isinstance(r, set) else {"FINISHED"}


class HP_OT_check_collisions(bpy.types.Operator):
    """Check all furniture against walls and each other"""
    bl_idname = "home_planner.check_collisions"
    bl_label = "Check All"

    def execute(self, context):
        hits = furniture.collisions()
        if not hits:
            self.report({"INFO"}, "No collisions")
        else:
            txt = "; ".join("%s hits %s" % (h["object"], ", ".join(c["with"] for c in h["collides_with"]))
                            for h in hits)
            self.report({"WARNING"}, txt)
        return {"FINISHED"}


class HP_OT_lock_to_floor(bpy.types.Operator):
    """Make the selected objects movable furniture (locked to the floor)"""
    bl_idname = "home_planner.lock_to_floor"
    bl_label = "Make Movable"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        n = 0
        for o in context.selected_objects:
            if o.type == "MESH":
                api.lock_to_floor(o)
                n += 1
        self.report({"INFO"}, "%d object(s) can now be moved on the floor" % n)
        return {"FINISHED"}


class HP_OT_backup(bpy.types.Operator):
    """Save a dated copy of this file next to it"""
    bl_idname = "home_planner.backup"
    bl_label = "Save Backup Copy"

    def execute(self, context):
        r = _run(self, api.backup)
        if isinstance(r, set):
            return r
        self.report({"INFO"}, "Saved %s" % r["backup"])
        return {"FINISHED"}


def _only_changed(name, look):
    """The look values that differ from what the part has now: only those become its own values,
    so it keeps following its house style for everything the person did not touch."""
    from . import parts
    k = parts._kind_for_object(name)
    o, _d = k.get(name)
    mod = k.mod(o)
    out = {}
    for p, v in look.items():
        cur = k.from_node(p, mod)
        if isinstance(v, float) and isinstance(cur, (int, float)) and not isinstance(cur, bool):
            same = abs(v - cur) < 0.05
        else:
            same = v == cur
        if not same:
            out[p] = v
    return out


def _is_door(o):
    from . import doors
    return o is not None and bool(util.get_json(o, doors.P_DOOR))


class HP_OT_door_flip(bpy.types.Operator):
    """Flip the door: hinge to the other side, or open into the other room"""
    bl_idname = "home_planner.door_flip"
    bl_label = "Flip Door"
    bl_options = {"REGISTER", "UNDO"}
    what: EnumProperty(items=[("HINGE", "Hinge", ""), ("SWING", "Opening side", "")])

    @classmethod
    def poll(cls, context):
        return _is_door(context.active_object)

    def execute(self, context):
        from . import doors
        kw = {"flip_hinge": True} if self.what == "HINGE" else {"flip_swing": True}
        r = _run(self, doors.set_part, context.active_object.name, **kw)
        return r if isinstance(r, set) else {"FINISHED"}


class HP_OT_edit_door(bpy.types.Operator):
    """Change this door's size and look, for this door or for all doors in its house style"""
    bl_idname = "home_planner.edit_door"
    bl_label = "Edit Door"
    bl_options = {"REGISTER", "UNDO"}
    width_cm: FloatProperty(name="Width (cm)", min=40, max=300, step=100, precision=1)
    height_cm: FloatProperty(name="Height (cm)", min=150, max=300, step=100, precision=1)
    style: EnumProperty(name="Style", items=[("Flat", "Flat", ""), ("Panels", "Panels", ""), ("Glass", "Glass", "")])
    panels: IntProperty(name="Panels", min=1, max=6)
    frame_width_cm: FloatProperty(name="Frame (cm)", min=2, max=10, precision=1)
    architrave_width_cm: FloatProperty(name="Architrave width (cm)", min=0, max=20, precision=1)
    architrave_thickness_cm: FloatProperty(name="Architrave depth (cm)", min=0, max=5, precision=1)
    scope: EnumProperty(name="Look applies to", items=[
        ("THIS", "This door only", "Size and look change for this door only"),
        ("ALL", "All doors in the house style", "Size changes here; the look changes for every door in the style")])

    @classmethod
    def poll(cls, context):
        return _is_door(context.active_object)

    def invoke(self, context, event):
        from . import doors
        d = doors.door_info(context.active_object.name)["door"]
        v = d["values"]
        self.width_cm, self.height_cm = d["width_cm"], d["height_cm"]
        self.style, self.panels = v["style"], v["panels"]
        self.frame_width_cm = v["frame_width_cm"]
        self.architrave_width_cm = v["architrave_width_cm"]
        self.architrave_thickness_cm = v["architrave_thickness_cm"]
        return context.window_manager.invoke_props_dialog(self, width=320)

    def execute(self, context):
        from . import doors
        o = context.active_object
        look = {"style": self.style, "panels": self.panels, "frame_width_cm": self.frame_width_cm,
                "architrave_width_cm": self.architrave_width_cm,
                "architrave_thickness_cm": self.architrave_thickness_cm}
        try:
            doors.set_part(o.name, width_cm=self.width_cm, height_cm=self.height_cm)
            if self.scope == "THIS":
                doors.set_part(o.name, **_only_changed(o.name, look))
            else:
                d = util.get_json(o, doors.P_DOOR)
                for k in look:
                    d.get("overrides", {}).pop(k, None)
                util.set_json(o, doors.P_DOOR, d)
                r = doors.set_style(d["style"], **look)
                self.report({"INFO"}, "%d door(s) in '%s' updated" % (r["doors"], d["style"]))
        except HPError as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


def _is_window(o):
    from . import windows
    return o is not None and bool(util.get_json(o, windows.P_WINDOW))


class HP_OT_window_flip(bpy.types.Operator):
    """Turn the window around: the window board goes to the other side of the wall"""
    bl_idname = "home_planner.window_flip"
    bl_label = "Flip Window"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return _is_window(context.active_object)

    def execute(self, context):
        from . import windows
        r = _run(self, windows.set_part, context.active_object.name, flip_inside=True)
        return r if isinstance(r, set) else {"FINISHED"}


class HP_OT_edit_window(bpy.types.Operator):
    """Change this window's size and look, for this window or for all windows in its house style"""
    bl_idname = "home_planner.edit_window"
    bl_label = "Edit Window"
    bl_options = {"REGISTER", "UNDO"}
    width_cm: FloatProperty(name="Width (cm)", min=20, max=600, step=100, precision=1)
    height_cm: FloatProperty(name="Height (cm)", min=20, max=300, step=100, precision=1)
    sill_cm: FloatProperty(name="Sill height (cm)", min=0, max=250, step=100, precision=1)
    casements: IntProperty(name="Casements", min=1, max=3)
    vertical_bars: IntProperty(name="Vertical bars", min=0, max=6)
    horizontal_bars: IntProperty(name="Horizontal bars", min=0, max=6)
    window_board: BoolProperty(name="Window board")
    scope: EnumProperty(name="Look applies to", items=[
        ("THIS", "This window only", "Size and look change for this window only"),
        ("ALL", "All windows in the house style",
         "Size changes here; the look changes for every window in the style")])

    @classmethod
    def poll(cls, context):
        return _is_window(context.active_object)

    def invoke(self, context, event):
        from . import windows
        d = windows.window_info(context.active_object.name)["window"]
        v = d["values"]
        self.width_cm, self.height_cm, self.sill_cm = d["width_cm"], d["height_cm"], d["sill_cm"]
        self.casements, self.vertical_bars, self.horizontal_bars = \
            v["casements"], v["vertical_bars"], v["horizontal_bars"]
        self.window_board = v["window_board"]
        return context.window_manager.invoke_props_dialog(self, width=320)

    def execute(self, context):
        from . import windows
        o = context.active_object
        look = {"casements": self.casements, "vertical_bars": self.vertical_bars,
                "horizontal_bars": self.horizontal_bars, "window_board": self.window_board}
        try:
            windows.set_part(o.name, width_cm=self.width_cm, height_cm=self.height_cm, sill_cm=self.sill_cm)
            if self.scope == "THIS":
                windows.set_part(o.name, **_only_changed(o.name, look))
            else:
                d = util.get_json(o, windows.P_WINDOW)
                for k in look:
                    d.get("overrides", {}).pop(k, None)
                util.set_json(o, windows.P_WINDOW, d)
                r = windows.set_style(d["style"], **look)
                self.report({"INFO"}, "%d window(s) in '%s' updated" % (r["windows"], d["style"]))
        except HPError as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


def _is_trim(o):
    from . import trims
    return o is not None and bool(util.get_json(o, trims.P_TRIM))


class HP_OT_edit_trim(bpy.types.Operator):
    """Change this skirting or ceiling trim, for this room or for all trim in its house style"""
    bl_idname = "home_planner.edit_trim"
    bl_label = "Edit Trim"
    bl_options = {"REGISTER", "UNDO"}
    profile: EnumProperty(name="Profile", items=[("Flat", "Flat", ""), ("Stepped", "Stepped", ""),
                                                 ("Rounded", "Rounded", "")])
    height_cm: FloatProperty(name="Height (cm)", min=0.5, max=50, precision=1)
    thickness_cm: FloatProperty(name="Thickness (cm)", min=0.2, max=10, precision=1)
    scope: EnumProperty(name="Applies to", items=[
        ("THIS", "This room only", "The change is for this trim only"),
        ("ALL", "All trim in the house style", "The change is for every trim in the style")])

    @classmethod
    def poll(cls, context):
        return _is_trim(context.active_object)

    def invoke(self, context, event):
        from . import trims
        v = trims.trim_info(context.active_object.name)["trim"]["values"]
        self.profile, self.height_cm, self.thickness_cm = v["profile"], v["height_cm"], v["thickness_cm"]
        return context.window_manager.invoke_props_dialog(self, width=320)

    def execute(self, context):
        from . import trims
        o = context.active_object
        look = {"profile": self.profile, "height_cm": self.height_cm, "thickness_cm": self.thickness_cm}
        try:
            if self.scope == "THIS":
                trims.set_part(o.name, **_only_changed(o.name, look))
            else:
                d = util.get_json(o, trims.P_TRIM)
                for k in look:
                    d.get("overrides", {}).pop(k, None)
                util.set_json(o, trims.P_TRIM, d)
                r = trims.KIND.set_style(d["style"], **look)
                self.report({"INFO"}, "%d trim(s) in '%s' updated" % (r, d["style"]))
        except HPError as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


def _is_kitchen(o):
    from . import kitchens
    return o is not None and bool(util.get_json(o, kitchens.P_CABINET) or util.get_json(o, kitchens.P_WORKTOP))


class HP_OT_edit_cabinet(bpy.types.Operator):
    """Change this cabinet: its width and type, and the look for this cabinet or the whole kitchen style"""
    bl_idname = "home_planner.edit_cabinet"
    bl_label = "Edit Cabinet"
    bl_options = {"REGISTER", "UNDO"}
    width_cm: FloatProperty(name="Width (cm)", min=10, max=150, step=500, precision=0)
    type: EnumProperty(name="Type", items=[(t, t, "") for t in ("Doors", "Drawers", "Sink", "Oven", "Dishwasher",
                                                                 "Open")])
    count: IntProperty(name="Doors or drawers", min=1, max=4)
    front_style: EnumProperty(name="Fronts", items=[("Flat", "Flat", ""), ("Shaker", "Shaker", "")])
    handle: EnumProperty(name="Handles", items=[("Bar", "Bar", ""), ("Knob", "Knob", ""), ("None", "None", "")])
    scope: EnumProperty(name="Look applies to", items=[
        ("THIS", "This cabinet only", "Fronts and handles change for this cabinet only"),
        ("ALL", "The whole kitchen style", "Fronts and handles change for every cabinet in the style")])

    @classmethod
    def poll(cls, context):
        from . import kitchens
        o = context.active_object
        return o is not None and bool(util.get_json(o, kitchens.P_CABINET))

    def invoke(self, context, event):
        from . import kitchens
        c = kitchens.info(context.active_object.name)["cabinet"]
        self.width_cm, self.type, self.count = c["width_cm"], c["type"], c["count"]
        self.front_style, self.handle = c["values"]["front_style"], c["values"]["handle"]
        return context.window_manager.invoke_props_dialog(self, width=320)

    def execute(self, context):
        from . import kitchens
        o = context.active_object
        look = {"front_style": self.front_style, "handle": self.handle}
        try:
            limit = 2 if self.type in ("Doors", "Sink") else 4
            kitchens.set_part(o.name, width_cm=self.width_cm, type=self.type, count=min(self.count, limit))
            if self.scope == "THIS":
                kitchens.set_part(o.name, **_only_changed(o.name, look))
            else:
                d = util.get_json(o, kitchens.P_CABINET)
                for k in look:
                    d.get("overrides", {}).pop(k, None)
                util.set_json(o, kitchens.P_CABINET, d)
                kitchens.CABINET.set_style(d["style"], **look)
        except HPError as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


_MATERIAL_ITEMS = []


def _material_items(self, context):
    _MATERIAL_ITEMS[:] = [(m.name, m.name.replace("MAT ", ""), "") for m in sorted(bpy.data.materials,
                                                                                   key=lambda m: m.name)
                          if m.name.startswith("MAT ")]
    return _MATERIAL_ITEMS or [("", "(no materials)", "")]


class HP_OT_kitchen_material(bpy.types.Operator):
    """Choose the material of the fronts or the worktop, for the whole kitchen style"""
    bl_idname = "home_planner.kitchen_material"
    bl_label = "Kitchen Material"
    bl_options = {"REGISTER", "UNDO"}
    target: EnumProperty(items=[("FRONT", "Fronts", ""), ("WORKTOP", "Worktop", "")])
    material: EnumProperty(name="Material", items=_material_items)

    @classmethod
    def poll(cls, context):
        return _is_kitchen(context.active_object)

    def execute(self, context):
        from . import kitchens
        o = context.active_object
        run = kitchens._runs().get((util.get_json(o, kitchens.P_CABINET) or util.get_json(o, kitchens.P_WORKTOP))["run"])
        try:
            if self.target == "FRONT":
                kitchens.CABINET.set_style(run["style"], front_material=self.material,
                                           plinth_material=self.material)
            else:
                kitchens.WORKTOP.set_style(run["worktop_style"], material=self.material)
        except HPError as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


def _is_wardrobe(o):
    from . import wardrobes
    return o is not None and bool(util.get_json(o, wardrobes.P_WARDROBE) or util.get_json(o, wardrobes.P_SLIDING))


class HP_OT_edit_wardrobe(bpy.types.Operator):
    """Change this wardrobe frame (width, interior) and the doors of the whole wardrobe"""
    bl_idname = "home_planner.edit_wardrobe"
    bl_label = "Edit Wardrobe"
    bl_options = {"REGISTER", "UNDO"}
    width_cm: FloatProperty(name="Frame width (cm)", min=20, max=150, step=500, precision=0)
    interior: EnumProperty(name="Interior", items=[("Rail", "Rail", "A shelf and a clothes rail"),
                                                   ("Shelves", "Shelves", ""),
                                                   ("Drawers", "Drawers", "Three drawers and a rail")])
    shelves: IntProperty(name="Shelves", min=1, max=8)
    doors: EnumProperty(name="Doors (whole wardrobe)", items=[("Hinged", "Hinged", ""), ("Sliding", "Sliding", ""),
                                                             ("None", "None", "")])

    @classmethod
    def poll(cls, context):
        from . import wardrobes
        o = context.active_object
        return o is not None and bool(util.get_json(o, wardrobes.P_WARDROBE))

    def invoke(self, context, event):
        from . import wardrobes
        w = wardrobes.info(context.active_object.name)["wardrobe"]
        self.width_cm, self.interior, self.shelves, self.doors = w["width_cm"], w["interior"], w["shelves"], w["doors"]
        return context.window_manager.invoke_props_dialog(self, width=320)

    def execute(self, context):
        from . import wardrobes
        o = context.active_object
        try:
            wardrobes.set_part(o.name, width_cm=self.width_cm, interior=self.interior, shelves=self.shelves)
            wardrobes.set_wardrobe(o.name, doors=self.doors)
        except HPError as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


_ROOM_ITEMS = []
_SURFACE_ITEMS = []


def _room_items(self, context):
    from . import finishes
    _ROOM_ITEMS[:] = [(r, r, "") for r in sorted({o[N.P_ROOM] for o in finishes._floors()})]
    return _ROOM_ITEMS or [("", "(no rooms)", "")]


def _surface_items(self, context):
    _SURFACE_ITEMS[:] = [("__clear__", "As built / house", "Remove this choice")] + [
        (m.name, m.name.replace("MAT ", ""), "") for m in sorted(bpy.data.materials, key=lambda m: m.name)
        if m.name.startswith("MAT ")]
    return _SURFACE_ITEMS


class HP_OT_pick_room(bpy.types.Operator):
    """Choose the room whose floor, walls and ceiling the panel shows"""
    bl_idname = "home_planner.pick_room"
    bl_label = "Pick Room"
    room: EnumProperty(name="Room", items=_room_items)

    def execute(self, context):
        context.scene["hp_ui_room"] = self.room
        return {"FINISHED"}


_ROOM_MAT_ITEMS = []


def _room_material_items(self, context):
    """Only what fits this part: no knobs or glass in the floor menu."""
    from . import finishes
    names = finishes.choices(self.part)["materials"]
    _ROOM_MAT_ITEMS[:] = [("__clear__", "As built / house", "Remove this choice")] + [
        (n, n.replace("MAT ", ""), "") for n in names]
    return _ROOM_MAT_ITEMS


class HP_OT_room_material(bpy.types.Operator):
    """Choose the material of a room's floor, walls or ceiling, or the default for the whole house"""
    bl_idname = "home_planner.room_material"
    bl_label = "Room Material"
    bl_options = {"REGISTER", "UNDO"}
    room: StringProperty(default="")
    part: EnumProperty(items=[("floor", "Floor", ""), ("walls", "Walls", ""), ("ceiling", "Ceiling", "")])
    material: EnumProperty(name="Material", items=_room_material_items)

    def execute(self, context):
        from . import finishes
        try:
            finishes.set_room_surface(self.part, None if self.material == "__clear__" else self.material,
                                      room=self.room or None)
        except HPError as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


classes = (HP_OT_door_flip, HP_OT_edit_door, HP_OT_window_flip, HP_OT_edit_window, HP_OT_edit_trim,
           HP_OT_edit_cabinet, HP_OT_kitchen_material, HP_OT_edit_wardrobe, HP_OT_pick_room, HP_OT_room_material,
           HP_OT_view_camera, HP_OT_walk, HP_OT_shading, HP_OT_render, HP_OT_set_surface, HP_OT_set_variant,
           HP_OT_show_category, HP_OT_move, HP_OT_rotate, HP_OT_turn, HP_OT_check_collisions,
           HP_OT_lock_to_floor, HP_OT_backup)


_SKY_ITEMS = []


def _sky_items(self, context):
    from . import sky
    global _SKY_ITEMS
    _SKY_ITEMS = [(s["name"], s["name"], s["path"]) for s in sky.skies()["skies"]]
    return _SKY_ITEMS


class HP_OT_set_sky(bpy.types.Operator):
    """Light the house with a real sky (in the Materials view and in renders)"""
    bl_idname = "home_planner.set_sky"
    bl_label = "Sky"
    bl_options = {"REGISTER", "UNDO"}
    sky: EnumProperty(name="Sky", items=_sky_items)

    def execute(self, context):
        from . import sky
        r = _run(self, sky.set_sky, self.sky)
        if isinstance(r, set):
            return r
        sync_sky_props(context.scene)
        if context.space_data and context.space_data.type == "VIEW_3D" and context.space_data.shading.type == "SOLID":
            context.space_data.shading.type = "MATERIAL"
        return {"FINISHED"}


class HP_OT_clear_sky(bpy.types.Operator):
    """Back to the file's own light"""
    bl_idname = "home_planner.clear_sky"
    bl_label = "As Built"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        from . import sky
        sky.clear_sky()
        return {"FINISHED"}


_syncing = False


def sync_sky_props(scene):
    """Put the sliders on the sky's values without setting the sky again."""
    from . import sky
    global _syncing
    s = sky._state()
    if not s:
        return
    _syncing = True
    try:
        scene.hp_sky_sun_from = s["sun_from"]
        scene.hp_sky_sun_height = s["sun_height"]
    finally:
        _syncing = False


def _sky_slider(self, context):
    from . import sky
    s = sky._state()
    if _syncing or not s:
        return
    sky.set_sky(s["path"], sun_from_deg=self.hp_sky_sun_from, sun_height_deg=self.hp_sky_sun_height,
                strength=s["strength"], sun_energy=s["sun_energy"])


def register_props():
    bpy.types.WindowManager.hp_move_what = EnumProperty(
        name="Move", items=[("GROUP", "Whole group", "Move the whole group (the dining table with its chairs)"),
                            ("PART", "Just this part", "Move only the part you clicked (one chair)")])
    bpy.types.Scene.hp_sky_sun_from = FloatProperty(
        name="Sun from", description="Where the sun comes from, in degrees (0 = +x, 90 = +y). Aim it through a window",
        min=-180, max=180, default=0, step=500, precision=0, update=_sky_slider)
    bpy.types.Scene.hp_sky_sun_height = FloatProperty(
        name="Sun height", description="The sun's height above the horizon. Low gives long patches of sun",
        min=2, max=85, default=25, step=100, precision=0, update=_sky_slider)
    bpy.types.Scene.hp_render_brighter = FloatProperty(
        name="Render brightness", description="Added to the brightness measured before each render. "
        "Above 0 is brighter, below 0 darker", min=-3, max=3, default=0, step=10, precision=1)


def unregister_props():
    if hasattr(bpy.types.WindowManager, "hp_move_what"):
        del bpy.types.WindowManager.hp_move_what
    for p in ("hp_sky_sun_from", "hp_sky_sun_height", "hp_render_brighter"):
        if hasattr(bpy.types.Scene, p):
            delattr(bpy.types.Scene, p)


classes = classes + (HP_OT_set_sky, HP_OT_clear_sky)


class HP_OT_wall_plaster(bpy.types.Operator):
    """A slight plaster feel on every wall colour (seen in the Materials view and renders)"""
    bl_idname = "home_planner.wall_plaster"
    bl_label = "Plaster Feel on Walls"
    bl_options = {"REGISTER", "UNDO"}
    on: BoolProperty(default=True)

    def execute(self, context):
        from . import finishes
        r = _run(self, finishes.set_wall_plaster, self.on)
        return r if isinstance(r, set) else {"FINISHED"}


classes = classes + (HP_OT_wall_plaster,)


class HP_OT_focus(bpy.types.Operator):
    """Show only this: frame it and hide other rooms, ceilings and roofs. Click again to go back"""
    bl_idname = "home_planner.focus"
    bl_label = "Focus"
    kind: StringProperty()
    name: StringProperty()

    def execute(self, context):
        from . import focus
        f = focus.focused()
        if f and f["kind"] == self.kind and (f["name"] or "") == self.name:
            focus.unfocus()
            return {"FINISHED"}
        r = _run(self, focus.focus, self.kind, self.name or None)
        return r if isinstance(r, set) else {"FINISHED"}


class HP_OT_select(bpy.types.Operator):
    """Select this, so its settings show in the panel"""
    bl_idname = "home_planner.select"
    bl_label = "Select"
    name: StringProperty()

    def execute(self, context):
        o = bpy.data.objects.get(self.name)
        if o is None:
            return {"CANCELLED"}
        for x in context.selected_objects:
            x.select_set(False)
        o.select_set(True)
        context.view_layer.objects.active = o
        return {"FINISHED"}


class HP_OT_room_camera(bpy.types.Operator):
    """Put a camera in the room's best corner and look through it"""
    bl_idname = "home_planner.room_camera"
    bl_label = "Add a Camera for This Room"
    bl_options = {"REGISTER", "UNDO"}
    room: StringProperty()

    def execute(self, context):
        r = _run(self, api.create_room_camera, self.room)
        if isinstance(r, set):
            return r
        api.view_camera(r["object"])
        return {"FINISHED"}


classes = classes + (HP_OT_focus, HP_OT_select, HP_OT_room_camera)


class HP_OT_simple_outliner(bpy.types.Operator):
    """Show only rooms, collections and things in the Outliner (no modifiers, materials or mesh data)"""
    bl_idname = "home_planner.simple_outliner"
    bl_label = "Simple Outliner"
    on: BoolProperty(default=True)

    def execute(self, context):
        from . import focus
        focus.simple_outliner(self.on)
        return {"FINISHED"}


classes = classes + (HP_OT_simple_outliner,)


class HP_OT_choose_house(bpy.types.Operator):
    """Choose nothing: the panel shows the whole house and its rooms"""
    bl_idname = "home_planner.choose_house"
    bl_label = "Whole House"

    def execute(self, context):
        for o in context.selected_objects:
            o.select_set(False)
        context.view_layer.objects.active = None
        context.view_layer.active_layer_collection = context.view_layer.layer_collection
        return {"FINISHED"}


classes = classes + (HP_OT_choose_house,)


class HP_OT_leaf(bpy.types.Operator):
    """Change how this door opens"""
    bl_idname = "home_planner.leaf"
    bl_label = "Door Leaf"
    bl_options = {"REGISTER", "UNDO"}
    what: EnumProperty(items=[("HINGE", "Other hinge side", "Hinge on the other edge, or slide the other way"),
                              ("SWING", "Opens the other way", "Swing towards the other face"),
                              ("KIND", "Hinged or sliding", "Turn on a hinge, or slide sideways")])

    def execute(self, context):
        from . import leaves
        o = context.active_object
        c = leaves._config(o)
        kw = {"HINGE": {"hinge": "right" if c["hinge"] == "left" else "left"},
              "SWING": {"swing": -c["swing"]},
              "KIND": {"kind": "slide" if c["kind"] == "hinge" else "hinge"}}[self.what]
        r = _run(self, leaves.open_leaf, o.name, **kw)
        return r if isinstance(r, set) else {"FINISHED"}


classes = classes + (HP_OT_leaf,)
