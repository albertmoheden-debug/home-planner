# SPDX-License-Identifier: GPL-3.0-or-later
"""Windows: geometry from the node group, inside and outside, house styles, drift, panel."""
import bpy

from helpers import SceneTest
from home_planner import gn
from home_planner.util import HPError
from test_doors import evaluated


class WindowTest(SceneTest):
    def setUp(self):
        super().setUp()
        hp = self.hp
        # room inside 0..400 x 0..300; a 30 cm outer wall drawn on its inside face, reaching outwards
        hp.draw_walls([[0, 0], [400, 0], [400, 300], [0, 300]], thickness_cm=30, closed=True, align="left",
                      name="Outer walls")
        hp.add_room("Room", [[0, 0], [400, 0], [400, 300], [0, 300]])
        self.r = hp.add_window("Outer walls", 0, 100, width_cm=120, height_cm=130, sill_cm=85)
        self.win = bpy.data.objects[self.r["object"]]

    def test_window_in_opening(self):
        o = self.win
        self.assertEqual(o.name, "Window · Room")
        self.assertEqual(self.r["room"], "Room")                   # found by itself
        op = self.hp.wall_info("Outer walls")["definition"]["openings"][0]
        self.assertEqual((op["kind"], op["sill_cm"], op["width_cm"]), ("window", 85.0, 120.0))
        self.assertAlmostEqual(o.location.x, 1.6, places=4)        # opening 100..220 cm
        self.assertAlmostEqual(o.location.z, 0.85, places=4)
        lo, hi, n, mats = evaluated(o)
        self.assertAlmostEqual(hi[2] - lo[2], 1.30, places=3)     # the frame fills the opening's height
        self.assertAlmostEqual(lo[2], 0.85, places=3)
        # the window board reaches into the room (y > 0); the sill reaches outside the wall (y < -0.3)
        self.assertAlmostEqual(hi[1], 0.025, places=3)
        self.assertLess(lo[1], -0.3)
        self.assertAlmostEqual(hi[0] - lo[0], 1.25, places=3)     # board overhang 2.5 cm each side
        self.assertEqual(mats, ["MAT Window Board", "MAT Window Glass", "MAT Window Sill", "MAT Window White"])

    def test_casements_and_bars(self):
        hp = self.hp
        two = evaluated(self.win)[2]
        hp.set_part(self.win.name, casements=1)
        one = evaluated(self.win)[2]
        self.assertLess(one, two)
        hp.set_part(self.win.name, vertical_bars=2, horizontal_bars=1)
        self.assertGreater(evaluated(self.win)[2], one)
        self.assertEqual(hp.window_info(self.win.name)["window"]["own_values"],
                         {"casements": 1, "vertical_bars": 2, "horizontal_bars": 1})
        with self.assertRaises(HPError):
            hp.set_part(self.win.name, casements="many")

    def test_opens_outwards(self):
        self.hp.set_part(self.win.name, open_angle_deg=90, window_board=False)
        lo, hi, _, _ = evaluated(self.win)
        self.assertLess(lo[1], -0.7)                    # casements swing out, away from the room
        self.assertLess(hi[1], 0.01)                    # nothing inside without the board

    def test_flip_inside(self):
        self.hp.set_part(self.win.name, flip_inside=True)
        lo, hi, _, _ = evaluated(self.win)
        self.assertAlmostEqual(hi[1], 0.04, places=3)   # the sill lip is now on the room side
        # and the board on the outside of the 30 cm wall
        self.assertAlmostEqual(lo[1], -0.325, places=3)

    def test_house_style_and_own_values(self):
        hp = self.hp
        w2 = hp.add_window("Outer walls", 1, 100, width_cm=60, height_cm=60, sill_cm=150)["object"]
        r = hp.set_style("Windows", vertical_bars=1)
        self.assertEqual((r["kind"], r["windows"]), ("window", 2))
        hp.set_part(w2, vertical_bars=0)
        hp.set_style("Windows", vertical_bars=2, casements=1)
        self.assertEqual(hp.window_info(self.win.name)["window"]["values"]["vertical_bars"], 2)
        self.assertEqual(hp.window_info(w2)["window"]["values"]["vertical_bars"], 0)   # own value kept
        self.assertEqual(hp.window_info(w2)["window"]["values"]["casements"], 1)
        hp.reset_part(w2)
        self.assertEqual(hp.part_info(w2)["window"]["values"]["vertical_bars"], 2)
        # door styles and window styles stay apart
        d = hp.add_door("Outer walls", 2, 100, opens_into="Room")["object"]
        self.assertEqual(hp.set_style("Interior doors", style="Panels")["kind"], "door")
        self.assertEqual(hp.door_info(d)["door"]["values"]["style"], "Panels")
        self.assertEqual(hp.set_style("Bathroom window", casements=1)["kind"], "window")
        with self.assertRaises(HPError):
            hp.set_style("Attic", casements=1, style="Flat")    # not clear which kind

    def test_size_and_sill_change_the_wall(self):
        hp = self.hp
        hp.set_part(self.win.name, width_cm=100, sill_cm=60, offset_cm=150)
        op = hp.wall_info("Outer walls")["definition"]["openings"][0]
        self.assertEqual((op["width_cm"], op["sill_cm"], op["offset_cm"]), (100.0, 60.0, 150.0))
        self.assertAlmostEqual(self.win.location.z, 0.6, places=4)
        self.assertAlmostEqual(self.win.location.x, 2.0, places=4)
        with self.assertRaises(HPError):
            hp.set_part(self.win.name, sill_cm=200)            # taller than the wall

    def test_check_finds_and_fixes_drift(self):
        hp = self.hp
        gn.set_input(self.win.modifiers["HP Window"], "Width", 1.0)
        issues = hp.check()["issues"]
        self.assertEqual(issues[0]["window_vs_opening"]["width_cm"], [100.0, 120.0])
        hp.check(fix="wall")
        self.assertAlmostEqual(gn.get_input(self.win.modifiers["HP Window"], "Width"), 1.2, places=5)
        self.assertEqual(hp.check()["issues"], [])

    def test_furniture_by_a_window_is_fine(self):
        r = self.hp.place_product("Desk", "Room", (120, 60, 75), location_cm=(160, 35))
        self.assertEqual(self.hp.collisions(r["object"]), [])

    def test_panel_operators(self):
        hp = self.hp
        w2 = hp.add_window("Outer walls", 1, 100, width_cm=60, height_cm=60, sill_cm=150)["object"]
        bpy.context.view_layer.objects.active = self.win
        look = dict(width_cm=110, height_cm=130, sill_cm=85, casements=1, vertical_bars=1, horizontal_bars=0,
                    window_board=True)
        self.assertEqual(bpy.ops.home_planner.edit_window(scope="THIS", **look), {"FINISHED"})
        self.assertEqual(hp.window_info(self.win.name)["window"]["width_cm"], 110.0)
        self.assertEqual(hp.window_info(w2)["window"]["values"]["casements"], 2)       # untouched
        bpy.ops.home_planner.edit_window(scope="ALL", **dict(look, casements=3))
        self.assertEqual(hp.window_info(w2)["window"]["values"]["casements"], 3)
        self.assertEqual(hp.window_info(self.win.name)["window"]["own_values"], {})
        self.assertEqual(bpy.ops.home_planner.window_flip(), {"FINISHED"})

    def test_bad_window_leaves_no_hole(self):
        with self.assertRaises(HPError):
            self.hp.add_window("Outer walls", 0, 100, height_cm=200, sill_cm=90)   # taller than the wall
        self.assertEqual(len(self.hp.wall_info("Outer walls")["definition"]["openings"]), 1)
