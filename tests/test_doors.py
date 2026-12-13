# SPDX-License-Identifier: GPL-3.0-or-later
"""Doors: Geometry Nodes geometry, house styles, keeping door and opening in step, swing area."""
import bpy

from helpers import SceneTest
from home_planner import doors as D
from home_planner import gn
from home_planner.util import HPError


def evaluated(o):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    vs = [ev.matrix_world @ v.co for v in me.vertices]
    mats = sorted({me.materials[p.material_index].name for p in me.polygons
                   if p.material_index < len(me.materials) and me.materials[p.material_index]})
    n = len(me.vertices)
    ev.to_mesh_clear()
    lo = [min(v[i] for v in vs) for i in range(3)]
    hi = [max(v[i] for v in vs) for i in range(3)]
    return lo, hi, n, mats


class DoorTest(SceneTest):
    def setUp(self):
        super().setUp()
        hp = self.hp
        # room inside 0..400 x 0..300, walls 10 cm outside it
        hp.draw_walls([[0, 0], [400, 0], [400, 300], [0, 300]], thickness_cm=10, closed=True, align="left",
                      name="Walls")
        hp.add_room("Room", [[0, 0], [400, 0], [400, 300], [0, 300]])
        self.r = hp.add_door("Walls", 0, 150, opens_into="Room")
        self.door = bpy.data.objects[self.r["object"]]

    def test_door_in_opening(self):
        self.assertEqual(self.door.name, "Door · Room")
        o = self.door
        self.assertAlmostEqual(o.location.x, 1.95, places=4)     # opening 150..240 cm
        self.assertAlmostEqual(o.location.y, -0.05, places=4)    # centre of the 10 cm wall
        lo, hi, n, mats = evaluated(o)
        # architraves reach (90/2 - 4.5/2 + 5.6) cm either side and up to 210 - 2.25 + 5.6
        self.assertAlmostEqual((hi[0] - lo[0]) * 100, 96.7, delta=0.05)
        self.assertAlmostEqual(hi[2] * 100, 213.35, delta=0.05)
        self.assertEqual(mats, ["MAT Door Handle", "MAT Door White"])
        wall = self.hp.wall_info("Walls")["definition"]
        self.assertEqual(len(wall["openings"]), 1)
        self.assertEqual(wall["openings"][0]["id"], self.r["opening_id"])

    def test_opens_into_the_room(self):
        self.hp.set_part(self.door.name, open_angle_deg=90)
        lo, hi, _, _ = evaluated(self.door)
        self.assertGreater(hi[1], 0.7)          # leaf reaches into the room (y > 0)
        self.assertGreater(lo[1], -0.2)         # not outside
        self.hp.set_part(self.door.name, flip_swing=True)
        lo, hi, _, _ = evaluated(self.door)
        self.assertLess(lo[1], -0.7)

    def test_styles(self):
        hp = self.hp
        flat = evaluated(self.door)[2]
        d2 = hp.add_door("Walls", 1, 100, opens_into="Room")["object"]
        hp.set_style("Interior doors", style="Panels", panels=2)
        self.assertGreater(evaluated(self.door)[2], flat)
        self.assertEqual(hp.door_info(d2)["door"]["values"]["style"], "Panels")
        hp.set_part(d2, style="Glass")                         # this door only
        self.assertIn("MAT Door Glass", evaluated(bpy.data.objects[d2])[3])
        hp.set_style("Interior doors", style="Flat")
        self.assertEqual(hp.door_info(self.door.name)["door"]["values"]["style"], "Flat")
        self.assertEqual(hp.door_info(d2)["door"]["values"]["style"], "Glass")   # own value kept
        hp.reset_part(d2)
        self.assertEqual(hp.door_info(d2)["door"]["values"]["style"], "Flat")
        with self.assertRaises(HPError):
            hp.set_style("Interior doors", style="Barn")

    def test_size_changes_the_wall_too(self):
        hp = self.hp
        hp.set_part(self.door.name, width_cm=100, offset_cm=140)
        op = hp.wall_info("Walls")["definition"]["openings"][0]
        self.assertEqual((op["width_cm"], op["offset_cm"]), (100.0, 140.0))
        self.assertAlmostEqual(gn.get_input(self.door.modifiers["HP Door"], "Width"), 1.0, places=5)
        self.assertAlmostEqual(self.door.location.x, 1.9, places=4)
        with self.assertRaises(HPError):
            hp.set_part(self.door.name, width_cm=500)          # does not fit the wall

    def test_check_finds_and_fixes_drift(self):
        hp = self.hp
        gn.set_input(self.door.modifiers["HP Door"], "Width", 0.8)   # someone edits the modifier
        issues = hp.check()["issues"]
        self.assertEqual(issues[0]["door_vs_opening"]["width_cm"], [80.0, 90.0])
        hp.check(fix="door")                                          # keep the person's 80 cm
        self.assertEqual(hp.wall_info("Walls")["definition"]["openings"][0]["width_cm"], 80.0)
        self.assertEqual(hp.check()["issues"], [])

    def test_swing_blocks_furniture(self):
        hp = self.hp
        r = hp.place_product("Cabinet", "Room", (60, 40, 90), location_cm=(195, 40))
        hits = hp.collisions(r["object"])[0]["collides_with"]
        self.assertEqual(hits[0]["kind"], "door swing")
        r = hp.move_furniture(r["object"], x_cm=330)            # beside the swing: free
        self.assertTrue(r["moved"], r)
        hp.place_product("Rug", "Room", (200, 140, 1), location_cm=(195, 100))  # flat: fine
        self.assertEqual(hp.collisions("Rug · Room"), [])

    def test_panel_operators(self):
        hp = self.hp
        d2 = hp.add_door("Walls", 1, 100, opens_into="Room")["object"]
        bpy.context.view_layer.objects.active = self.door
        hinge = gn.get_input(self.door.modifiers["HP Door"], "Hinge At +X")
        self.assertEqual(bpy.ops.home_planner.door_flip(what="HINGE"), {"FINISHED"})
        self.assertNotEqual(gn.get_input(self.door.modifiers["HP Door"], "Hinge At +X"), hinge)
        look = dict(width_cm=85, height_cm=205, style="Glass", panels=3, frame_width_cm=4.5,
                    architrave_width_cm=7, architrave_thickness_cm=1.5)
        bpy.ops.home_planner.edit_door(scope="THIS", **look)
        self.assertEqual(hp.door_info(self.door.name)["door"]["width_cm"], 85.0)
        self.assertEqual(hp.door_info(d2)["door"]["values"]["style"], "Flat")      # other door untouched
        bpy.ops.home_planner.edit_door(scope="ALL", **dict(look, style="Panels"))
        self.assertEqual(hp.door_info(d2)["door"]["values"]["style"], "Panels")    # whole house style
        self.assertEqual(hp.door_info(d2)["door"]["values"]["architrave_width_cm"], 7.0)
        self.assertEqual(hp.door_info(self.door.name)["door"]["own_values"], {})

    def test_bad_door_leaves_no_hole(self):
        with self.assertRaises(HPError):
            self.hp.add_door("Walls", 0, 350, width_cm=90)       # runs past the corner
        self.assertEqual(len(self.hp.wall_info("Walls")["definition"]["openings"]), 1)

    # --- the panels show in solid view, older groups are rebuilt, the dialog keeps the style

    def test_panels_have_sloping_edges(self):
        self.hp.set_part(self.door.name, style="Panels", panels=2)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        ev = self.door.evaluated_get(dg)
        me = ev.to_mesh()
        sloped = sum(1 for p in me.polygons if 0.05 < abs(p.normal.y) < 0.99 and p.area > 1e-5)
        ev.to_mesh_clear()
        self.assertGreaterEqual(sloped, 16)       # 2 panels x 4 slopes x 2 faces

    def test_old_group_is_rebuilt_with_values_kept(self):
        o = self.door
        self.hp.set_part(o.name, style="Glass", open_angle_deg=40, frame_width_cm=6)
        ng = bpy.data.node_groups[D.GROUP]
        ng["hp_build"] = 1                         # as saved by an older Home Planner
        D.upgrade()
        new = bpy.data.node_groups[D.GROUP]
        self.assertEqual(new.get("hp_build"), D.BUILD)
        mod = D.KIND.mod(o)
        self.assertEqual(mod.node_group, new)
        self.assertEqual(gn.get_input(mod, "Style"), "Glass")
        self.assertAlmostEqual(gn.get_input(mod, "Frame Width"), 0.06, places=4)
        self.assertAlmostEqual(gn.get_input(mod, "Open Angle"), 0.6981, places=3)
        self.assertIsNone(bpy.data.node_groups.get(D.GROUP + " (old)"))
        D.upgrade()                                # up to date: nothing happens
        self.assertEqual(bpy.data.node_groups[D.GROUP], new)

    def test_edit_dialog_keeps_untouched_values_on_the_style(self):
        o = self.door
        v = D.door_info(o.name)["door"]["values"]
        for x in bpy.context.view_layer.objects:
            x.select_set(False)
        bpy.context.view_layer.objects.active = o
        with bpy.context.temp_override(active_object=o, object=o):
            r = bpy.ops.home_planner.edit_door("EXEC_DEFAULT", width_cm=90, height_cm=210, style="Panels",
                                               panels=v["panels"], frame_width_cm=v["frame_width_cm"],
                                               architrave_width_cm=v["architrave_width_cm"],
                                               architrave_thickness_cm=v["architrave_thickness_cm"], scope="THIS")
        self.assertEqual(r, {"FINISHED"})
        self.assertEqual(D.door_info(o.name)["door"]["own_values"], {"style": "Panels"})
