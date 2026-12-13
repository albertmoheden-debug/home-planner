# SPDX-License-Identifier: GPL-3.0-or-later
"""The beginner panel: View3D sidebar (N), tab 'Home Planner'."""

import math

import bpy
from mathutils import Matrix, Vector

from . import furniture, groups, mcpport, measure, surfaces, variants
from .ops import looking_through
from . import naming as N

TAB = "Home Planner"


class _Base:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = TAB


class HP_PT_main(_Base, bpy.types.Panel):
    bl_label = "Home Planner"
    bl_idname = "HP_PT_main"

    def draw(self, context):
        col = self.layout.column(align=True)
        row = col.row(align=True)
        sh = context.space_data.shading.type if context.space_data else "SOLID"
        row.operator("home_planner.shading", text="Fast", depress=sh == "SOLID").mode = "SOLID"
        row.operator("home_planner.shading", text="Materials", depress=sh == "MATERIAL").mode = "MATERIAL"
        col.operator("home_planner.render", icon="RENDER_STILL")
        col.prop(context.scene, "hp_render_brighter", slider=True)
        if mcpport.state["error"] or mcpport.state["moved_from"]:     # only when it matters
            col.label(text=mcpport.label(), icon="LINKED")


def _surface_row(col, label, room, part, current, how):
    r = col.row(align=True)
    r.label(text=label)
    text = (current or "as built").replace("MAT ", "")
    if how == "house" and room:
        text += " (house)"
    op = r.operator_menu_enum("home_planner.room_material", "material", text=text)
    op.room, op.part = room, part


def _draw_leaf(context, col):
    """A hand-built door or cupboard front is chosen: open and close it."""
    from . import leaves
    o = context.active_object
    if o is None or not o.select_get() or not leaves.looks_like_leaf(o):
        return
    c = leaves._config(o)
    col.separator()
    box = col.box().column(align=True)
    box.label(text=o.name, icon="ARROW_LEFTRIGHT" if c["kind"] == "slide" else "LOOP_FORWARDS")
    box.prop(o, "hp_leaf_open", text="Slide open" if c["kind"] == "slide" else "Open", slider=True)
    row = box.row(align=True)
    row.operator("home_planner.leaf", text="Other side").what = "HINGE"
    if c["kind"] == "hinge":
        row.operator("home_planner.leaf", text="Other way").what = "SWING"
    box.operator("home_planner.leaf", text="Make it sliding" if c["kind"] == "hinge" else "Make it hinged").what = "KIND"


def _focus_button(col, kind, name):
    from . import focus
    f = focus.focused()
    on = bool(f and f["kind"] == kind and f["name"] == name)
    op = col.operator("home_planner.focus", text="Back" if on else "Focus", icon="LOOP_BACK" if on else "ZOOM_SELECTED",
                      depress=on)
    op.kind, op.name = kind, name or ""


class HP_PT_chosen(_Base, bpy.types.Panel):
    """The settings of what is chosen. Click a room's floor, a piece of furniture or a picture
    wall (or a collection in the Outliner). Nothing chosen: the whole house and its rooms."""
    bl_label = ""
    bl_parent_id = "HP_PT_main"

    def draw_header(self, context):
        from . import focus
        t = focus.target_from(context)
        icon = {"house": "HOME", "room": "MESH_PLANE", "furniture": "OBJECT_DATA", "selector": "PRESET",
                "part": "MODIFIER"}[t["kind"]]
        text = {"house": "Whole house", "room": "Room · %s" % t["name"]}.get(t["kind"], t["name"])
        self.layout.label(text=text, icon=icon)

    def draw(self, context):
        from . import focus
        col = self.layout.column(align=True)
        t = focus.target_from(context)
        f = focus.focused()
        if f and not (f["kind"] == t["kind"] and f["name"] == t["name"]):
            op = col.operator("home_planner.focus", text="Back from Focus", icon="LOOP_BACK")
            op.kind, op.name = f["kind"], f["name"] or ""
            col.separator()
        if t["kind"] != "house":
            col.operator("home_planner.choose_house", text="Whole house", icon="HOME")
            col.separator()
        getattr(self, "draw_" + t["kind"])(context, col, t)
        _draw_leaf(context, col)

    def draw_house(self, context, col, t):
        from . import finishes
        rooms = finishes.room_surfaces()
        if rooms["rooms"]:
            for part in finishes.PARTS:
                _surface_row(col, part.capitalize(), "", part, rooms["house"].get(part), "house")
        if finishes.wall_materials():
            on = bool(context.scene.get("hp_wall_plaster"))
            col.operator("home_planner.wall_plaster", icon="TEXTURE", depress=on).on = not on
        for s in surfaces.surfaces():
            row = col.row()
            row.label(text=s["surface"])
            cur = (s["current"] or "-").replace("MAT ", "")
            row.operator_menu_enum("home_planner.set_surface", "option", text=cur).surface = s["surface"]
        floors = sorted(finishes._floors(), key=lambda o: o[N.P_ROOM])
        if floors:
            col.separator()
            col.label(text="Rooms")
            grid = col.grid_flow(columns=2, align=True, even_columns=True)
            for o in floors:
                grid.operator("home_planner.select", text=o[N.P_ROOM]).name = o.name
        if any(furniture.movable(o) for o in context.scene.objects):
            col.separator()
            col.operator("home_planner.check_collisions", text="Check furniture", icon="CHECKMARK")
        if not floors:
            col.label(text="Ask the AI to build the house first")

    def draw_room(self, context, col, t):
        from . import finishes
        from . import trims as trims_mod
        room = t["name"]
        try:
            this = finishes.room_surfaces(room)["rooms"][0]
        except Exception:
            this = None
        if this:
            for part in finishes.PARTS:
                v = this[part]
                if v is not None:
                    _surface_row(col, part.capitalize(), room, part, v["material"], v["from"])
                    if v["approximate"]:
                        col.label(text="Approximate colour: check a sample", icon="INFO")
        for tr in trims_mod.trims():
            if tr["room"] == room:
                label = "Skirting" if tr["where"] == "floor" else "Ceiling trim"
                col.operator("home_planner.select", text="%s: %s" % (label, tr["house_style"]),
                             icon="MOD_SOLIDIFY").name = tr["object"]
        col.separator()
        cam = next((o for o in context.scene.objects if o.type == "CAMERA" and o.get(N.P_ROOM) == room), None)
        if cam is not None:
            col.operator("home_planner.view_camera", text="Look from the room's camera",
                         icon="VIEW_CAMERA", depress=looking_through(context, cam.name)).name = cam.name
        else:
            col.operator("home_planner.room_camera", icon="VIEW_CAMERA").room = room
        _focus_button(col, "room", room)

    def draw_furniture(self, context, col, t):
        p = bpy.data.objects.get(t["name"])
        if p is None:
            return
        if furniture.is_group_part(context.active_object):
            col.row(align=True).prop(context.window_manager, "hp_move_what", expand=True)
        st = p.get(N.P_STATUS)
        if st:
            col.label(text=st, icon="CHECKMARK" if st.startswith("model ok") else "ERROR")
        col.label(text="Drag the arrows, or:", icon="INFO")
        row = col.row(align=True)
        row.operator("home_planner.move", icon="VIEW_PAN").axis = "XY"
        row.operator("home_planner.rotate", icon="FILE_REFRESH")
        row = col.row(align=True)
        row.operator("home_planner.turn", text="-90°").degrees = -90
        row.operator("home_planner.turn", text="+90°").degrees = 90
        col.label(text="X %.1f  Y %.1f cm  %.0f°" % (p.location.x * 100, p.location.y * 100,
                                                   math.degrees(p.rotation_euler.z) % 360))
        live = furniture.live_state()
        if live["object"] == p.name and live["hits"]:
            box = col.box()
            box.alert = True
            for h in live["hits"]:
                depth = " (%.1f cm)" % h["overlap_cm"] if h.get("overlap_cm") is not None else ""
                box.label(text="Hits %s%s" % (h["with"], depth), icon="ERROR")
        elif live["object"] == p.name:
            col.label(text="Free", icon="CHECKMARK")
        col.separator()
        _focus_button(col, "furniture", t["name"])

    def draw_selector(self, context, col, t):
        e = bpy.data.objects.get(t["name"])
        if e is not None and variants._prop_of(e):
            col.prop(e, '["%s"]' % variants._prop_of(e), text="")
        _focus_button(col, "selector", t["name"])

    def draw_part(self, context, col, t):
        col.label(text="Its settings are below", icon="INFO")


class HP_PT_sky(_Base, bpy.types.Panel):
    bl_label = "Sky"
    bl_parent_id = "HP_PT_main"

    def draw(self, context):
        from . import sky
        col = self.layout.column(align=True)
        s = sky._state()
        col.operator_menu_enum("home_planner.set_sky", "sky", text=s["name"] if s else "As built", icon="WORLD")
        col.prop(context.scene.view_settings, "exposure", text="View brightness", slider=True)
        if s:
            col.prop(context.scene, "hp_sky_sun_from", slider=True)
            col.prop(context.scene, "hp_sky_sun_height", slider=True)
            col.operator("home_planner.clear_sky", icon="LOOP_BACK")
            if context.space_data and context.space_data.shading.type == "SOLID":
                col.label(text="Shown in the Materials view", icon="INFO")


class HP_PT_cameras(_Base, bpy.types.Panel):
    bl_label = "Cameras"
    bl_parent_id = "HP_PT_main"

    def draw(self, context):
        col = self.layout.column(align=True)
        cams = [o for o in context.scene.objects if o.type == "CAMERA"]
        # a room's own camera sits in that room's section; here only the other views
        others = [c for c in cams if not c.get(N.P_ROOM)]
        if not cams:
            col.label(text="No cameras yet. Ask the AI to add one per room.")
        elif not others:
            col.label(text="Room cameras are under each room")
        for c in sorted(others, key=lambda o: o.name):
            label = c.name.split(" · ", 1)[-1] if " · " in c.name else c.name
            on = looking_through(context, c.name)
            col.operator("home_planner.view_camera", text=label, icon="VIEW_CAMERA", depress=on).name = c.name
        if looking_through(context):
            col.label(text="Click the camera again to look around", icon="INFO")
        col.separator()
        col.operator("home_planner.walk", icon="MOD_DYNAMICPAINT")
        col.label(text="WASD + mouse. Esc stops", icon="INFO")


class HP_PT_variants(_Base, bpy.types.Panel):
    bl_label = "Variants"
    bl_parent_id = "HP_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        col = self.layout.column()
        sels = [o for o in context.scene.objects if variants.is_selector(o)]
        if not sels:
            col.label(text="No variants in this file")
        for e in sorted(sels, key=lambda o: o.name):
            p = variants._prop_of(e)
            title = e.name[len(N.SELECTOR_PREFIX) + 3:] if e.name.startswith(N.SELECTOR_PREFIX + N.SEP) else e.name
            col.label(text=title)
            col.prop(e, '["%s"]' % p, text="")


class HP_PT_groups(_Base, bpy.types.Panel):
    bl_label = "Show and Hide"
    bl_parent_id = "HP_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        col = self.layout.column(align=True)
        on = bool(context.scene.get("hp_simple_outliner"))
        col.operator("home_planner.simple_outliner", icon="OUTLINER", depress=on).on = not on
        col.separator()
        g = groups.groups()
        lcs = {lc.collection.name: lc for lc in groups._layer_collections()}
        if g["rooms"]:
            col.label(text="Rooms")
            for r in g["rooms"]:
                lc = lcs[r["collection"]]
                col.prop(lc, "hide_viewport", text=r["room"], invert_checkbox=True, emboss=True)
        if g["categories"]:
            col.separator()
            col.label(text="Things")
            for cat, items in sorted(g["categories"].items()):
                vis = any(i["visible"] for i in items)
                row = col.row(align=True)
                op = row.operator("home_planner.show_category", text=cat,
                                  icon="HIDE_OFF" if vis else "HIDE_ON", depress=vis)
                op.category = cat
                op.visible = not vis
        for t in g["top"]:
            if t["collection"] in (N.REFERENCES, N.WIP):
                lc = lcs[t["collection"]]
                col.prop(lc, "hide_viewport", text=t["collection"], invert_checkbox=True)


class HP_GGT_furniture(bpy.types.GizmoGroup):
    """Arrows on the clicked furniture: red and green slide it along its width and depth, the
    middle moves it freely, the ring turns it."""
    bl_idname = "HP_GGT_furniture"
    bl_label = "Move Furniture"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"3D", "PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and furniture.piece(context.active_object) is not None

    def setup(self, context):
        def styled(g, color):
            g.color = color
            g.alpha = 0.75
            g.color_highlight = tuple(min(1.0, c + 0.25) for c in color)
            g.alpha_highlight = 1.0
            g.line_width = 3
            return g

        self.x = styled(self.gizmos.new("GIZMO_GT_arrow_3d"), (0.95, 0.3, 0.3))
        op = self.x.target_set_operator("home_planner.move")
        op.axis, op.drag = "X", True
        self.x.length = 1.4
        self.y = styled(self.gizmos.new("GIZMO_GT_arrow_3d"), (0.45, 0.85, 0.3))
        op = self.y.target_set_operator("home_planner.move")
        op.axis, op.drag = "Y", True
        self.y.length = 1.4
        self.free = styled(self.gizmos.new("GIZMO_GT_move_3d"), (1.0, 1.0, 1.0))
        self.free.draw_options = {"FILL", "ALIGN_VIEW"}
        self.free.scale_basis = 0.18
        op = self.free.target_set_operator("home_planner.move")
        op.axis, op.drag = "XY", True
        self.ring = styled(self.gizmos.new("GIZMO_GT_dial_3d"), (0.35, 0.55, 1.0))
        self.ring.line_width = 3
        self.ring.scale_basis = 0.8
        self.ring.target_set_operator("home_planner.rotate").drag = True

    def draw_prepare(self, context):
        p = furniture.piece(context.active_object)
        if p is None:
            return
        quad, z0, _ = furniture.footprint(p)
        c = Vector((sum(q[0] for q in quad) / 4, sum(q[1] for q in quad) / 4, z0 + 0.02))
        base = Matrix.Translation(c) @ Matrix.Rotation(p.matrix_world.to_euler().z, 4, "Z")
        self.x.matrix_basis = base @ Matrix.Rotation(math.pi / 2, 4, "Y")     # arrow +Z -> its +X
        self.y.matrix_basis = base @ Matrix.Rotation(-math.pi / 2, 4, "X")    # arrow +Z -> its +Y
        self.free.matrix_basis = base
        self.ring.matrix_basis = base



class HP_PT_door(_Base, bpy.types.Panel):
    bl_label = "Door"
    bl_parent_id = "HP_PT_main"

    @classmethod
    def poll(cls, context):
        from . import doors, util
        o = context.active_object
        return o is not None and bool(util.get_json(o, doors.P_DOOR))

    def draw(self, context):
        from . import doors, gn
        o = context.active_object
        col = self.layout.column(align=True)
        try:
            d = doors.door_info(o.name)["door"]
        except Exception as e:  # a broken link to the wall: say so instead of failing to draw
            col.label(text=str(e), icon="ERROR")
            col.label(text="Ask the AI to run check()")
            return
        col.label(text=o.name, icon="OBJECT_DATA")
        col.label(text="%g × %g cm · %s" % (d["width_cm"], d["height_cm"], d["values"]["style"]))
        col.label(text="House style: %s%s" % (d["house_style"], " (own changes)" if d["own_values"] else ""))
        col.operator("home_planner.edit_door", text="Edit Door…", icon="PREFERENCES")
        row = col.row(align=True)
        row.operator("home_planner.door_flip", text="Flip hinge").what = "HINGE"
        row.operator("home_planner.door_flip", text="Flip side").what = "SWING"
        item = gn.input_item(o.modifiers["HP Door"], "Open Angle")
        if item is not None:
            col.prop(item, "value", text="Open", slider=True)


class HP_PT_kitchen(_Base, bpy.types.Panel):
    bl_label = "Kitchen"
    bl_parent_id = "HP_PT_main"

    @classmethod
    def poll(cls, context):
        from . import kitchens, util
        o = context.active_object
        return o is not None and bool(util.get_json(o, kitchens.P_CABINET) or util.get_json(o, kitchens.P_WORKTOP))

    def draw(self, context):
        from . import kitchens, util
        o = context.active_object
        col = self.layout.column(align=True)
        try:
            k = kitchens.kitchen_info(o.name)
        except Exception as e:
            col.label(text=str(e), icon="ERROR")
            col.label(text="Ask the AI to run check()")
            return
        col.label(text=k["kitchen"], icon="OBJECT_DATA")
        col.label(text="%g cm long, worktop at %g cm" % (k["length_cm"], k.get("worktop_height_cm", 0)))
        c = util.get_json(o, kitchens.P_CABINET)
        if c:
            m = k["modules" if c["row"] == "base" else "wall_modules"][c["index"]]
            col.label(text="This cabinet: %g cm, %s" % (m["width_cm"], m["type"]))
            col.operator("home_planner.edit_cabinet", text="Edit Cabinet…", icon="PREFERENCES")
        look = k.get("look", {})
        row = col.row(align=True)
        row.label(text="Fronts")
        row.operator_menu_enum("home_planner.kitchen_material", "material",
                               text=(look.get("front_material") or "-").replace("MAT ", "")).target = "FRONT"
        if k["worktop_object"]:
            top = kitchens.info(k["worktop_object"])["worktop"]["values"]
            row = col.row(align=True)
            row.label(text="Worktop")
            row.operator_menu_enum("home_planner.kitchen_material", "material",
                                   text=(top["material"] or "-").replace("MAT ", "")).target = "WORKTOP"
        for w in k["warnings"]:
            col.label(text=w, icon="ERROR")


class HP_PT_wardrobe(_Base, bpy.types.Panel):
    bl_label = "Wardrobe"
    bl_parent_id = "HP_PT_main"

    @classmethod
    def poll(cls, context):
        from . import util, wardrobes
        o = context.active_object
        return o is not None and bool(util.get_json(o, wardrobes.P_WARDROBE) or util.get_json(o, wardrobes.P_SLIDING))

    def draw(self, context):
        from . import gn, util, wardrobes
        o = context.active_object
        col = self.layout.column(align=True)
        try:
            w = wardrobes.wardrobe_info(o.name)
        except Exception as e:
            col.label(text=str(e), icon="ERROR")
            col.label(text="Ask the AI to run check()")
            return
        col.label(text=w["wardrobe"], icon="OBJECT_DATA")
        col.label(text="%g cm long, %g cm high, %s doors" % (w["length_cm"], w["height_cm"], w["doors"].lower()))
        f = util.get_json(o, wardrobes.P_WARDROBE)
        if f:
            m = w["modules"][f["index"]]
            col.label(text="This frame: %g cm, %s" % (m["width_cm"], m["interior"].lower()))
            col.operator("home_planner.edit_wardrobe", text="Edit Wardrobe…", icon="PREFERENCES")
            item = gn.input_item(o.modifiers[wardrobes.MODIFIER], "Open Angle")
            if item is not None and w["doors"] == "Hinged":
                col.prop(item, "value", text="Open", slider=True)
        else:
            item = gn.input_item(o.modifiers[wardrobes.SLIDING_MOD], "Open")
            if item is not None:
                col.prop(item, "value", text="Open", slider=True)
        for x in w["warnings"]:
            col.label(text=x, icon="ERROR")


class HP_PT_trim(_Base, bpy.types.Panel):
    bl_label = "Trim"
    bl_parent_id = "HP_PT_main"

    @classmethod
    def poll(cls, context):
        from . import trims, util
        o = context.active_object
        return o is not None and bool(util.get_json(o, trims.P_TRIM))

    def draw(self, context):
        from . import trims
        o = context.active_object
        col = self.layout.column(align=True)
        try:
            d = trims.trim_info(o.name)["trim"]
        except Exception as e:
            col.label(text=str(e), icon="ERROR")
            col.label(text="Ask the AI to run check()")
            return
        v = d["values"]
        col.label(text=o.name, icon="OBJECT_DATA")
        col.label(text="%s, %g × %g cm, %g m" % (v["profile"], v["height_cm"], v["thickness_cm"],
                                                round(d["length_cm"] / 100.0, 1)))
        col.label(text="House style: %s%s" % (d["house_style"], " (own changes)" if d["own_values"] else ""))
        col.operator("home_planner.edit_trim", text="Edit Trim…", icon="PREFERENCES")


class HP_PT_window(_Base, bpy.types.Panel):
    bl_label = "Window"
    bl_parent_id = "HP_PT_main"

    @classmethod
    def poll(cls, context):
        from . import util, windows
        o = context.active_object
        return o is not None and bool(util.get_json(o, windows.P_WINDOW))

    def draw(self, context):
        from . import gn, windows
        o = context.active_object
        col = self.layout.column(align=True)
        try:
            d = windows.window_info(o.name)["window"]
        except Exception as e:  # a broken link to the wall: say so instead of failing to draw
            col.label(text=str(e), icon="ERROR")
            col.label(text="Ask the AI to run check()")
            return
        v = d["values"]
        col.label(text=o.name, icon="OBJECT_DATA")
        col.label(text="%g × %g cm, sill %g cm" % (d["width_cm"], d["height_cm"], d["sill_cm"]))
        col.label(text="%d casement%s%s" % (v["casements"], "" if v["casements"] == 1 else "s",
                                           ", glazing bars" if v["vertical_bars"] or v["horizontal_bars"] else ""))
        col.label(text="House style: %s%s" % (d["house_style"], " (own changes)" if d["own_values"] else ""))
        col.operator("home_planner.edit_window", text="Edit Window…", icon="PREFERENCES")
        col.operator("home_planner.window_flip", text="Flip inside and outside")
        item = gn.input_item(o.modifiers[windows.MODIFIER], "Open Angle")
        if item is not None:
            col.prop(item, "value", text="Open", slider=True)


class HP_PT_measure(_Base, bpy.types.Panel):
    bl_label = "Measure"
    bl_parent_id = "HP_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        col = self.layout.column(align=True)
        col.operator("home_planner.measure_tool", icon="DRIVER_DISTANCE")
        r = measure.last_result()
        if r is None:
            r = context.scene.get("hp_last_measure_cm")
        flat = context.scene.get("hp_last_measure_floor_cm")
        if r is not None:
            col.label(text="Last: %.1f cm" % r)
            if flat is not None and abs(flat - r) > 1.0:
                col.label(text="Along the floor: %.1f cm" % flat)
        for o in context.scene.objects:
            if o.get(N.P_KIND) == "floorplan":
                col.separator()
                col.prop(o, "color", index=3, text="Floor plan", slider=True)
                break


classes = (HP_PT_main, HP_PT_chosen, HP_PT_sky, HP_PT_cameras, HP_PT_variants, HP_PT_door, HP_PT_window, HP_PT_kitchen, HP_PT_wardrobe, HP_PT_trim, HP_PT_measure,
           HP_PT_groups, HP_GGT_furniture)
