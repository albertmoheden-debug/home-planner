# SPDX-License-Identifier: GPL-3.0-or-later
"""Kitchens: a run of cabinets along a wall, wall cabinets, the worktop, styles and collisions."""
import bpy

from helpers import SceneTest
from home_planner.util import HPError
from test_doors import evaluated


class KitchenTest(SceneTest):
    def setUp(self):
        super().setUp()
        hp = self.hp
        # room inside 0..400 x 0..300, walls 10 cm outside it
        hp.draw_walls([[0, 0], [400, 0], [400, 300], [0, 300]], thickness_cm=10, closed=True, align="left",
                      name="Walls")
        hp.add_room("Room", [[0, 0], [400, 0], [400, 300], [0, 300]])
        self.k = hp.add_kitchen("Walls", 0, 50, [(60, "Drawers"), (60, "Sink"), (60, "Dishwasher"), (60, "Oven"), 40],
                                wall_modules=[60, 60, 60, 60])
        self.cab = [m["object"] for m in self.k["modules"]]
        self.wall_cab = [m["object"] for m in self.k["wall_modules"]]

    def obj(self, name):
        return bpy.data.objects[name]

    def test_run_along_the_wall(self):
        k = self.k
        self.assertEqual(k["kitchen"], "Kitchen · Room")
        self.assertEqual(k["length_cm"], 280.0)
        self.assertEqual(k["worktop_height_cm"], 80 + 8 + 3.8)
        self.assertEqual(k["warnings"], [])
        self.assertEqual(self.cab[0], "Cabinet · Room")
        self.assertEqual([m["count"] for m in k["modules"]], [3, 2, 3, 3, 1])
        c0 = self.obj(self.cab[0])
        self.assertAlmostEqual(c0.location.x, 0.8, places=4)
        self.assertAlmostEqual(c0.location.y, 0.0, places=4)
        lo, hi, _, mats = evaluated(c0)
        self.assertAlmostEqual(hi[0] - lo[0], 0.6, places=3)
        self.assertAlmostEqual(lo[1], 0.0, places=4)              # against the wall
        self.assertAlmostEqual(hi[2], 0.88, places=4)             # 80 cm carcass on an 8 cm plinth
        self.assertGreater(hi[1], 0.6)                            # handles in front of the fronts
        self.assertIn("MAT Kitchen Front White", mats)
        top = self.obj(k["worktop_object"])
        lo, hi, _, mats = evaluated(top)
        self.assertAlmostEqual(hi[0] - lo[0], 2.8, places=4)
        self.assertAlmostEqual(lo[2], 0.88, places=4)
        self.assertAlmostEqual(hi[2], 0.918, places=4)
        self.assertAlmostEqual(hi[1], 0.62, places=4)
        self.assertEqual(mats, ["MAT Worktop Oak"])

    def test_module_types(self):
        sink = evaluated(self.obj(self.cab[1]))
        self.assertIn("MAT Kitchen Steel", sink[3])
        self.assertGreater(sink[1][2], 1.1)                       # the tap stands on the worktop
        oven = evaluated(self.obj(self.cab[3]))
        self.assertIn("MAT Kitchen Oven Glass", oven[3])
        wall = evaluated(self.obj(self.wall_cab[0]))
        self.assertAlmostEqual(wall[0][2], 1.5, places=4)
        self.assertAlmostEqual(wall[1][2], 2.3, places=4)
        self.assertLess(wall[1][1], 0.40)                         # 37 cm deep plus handles
        with self.assertRaises(HPError):
            self.hp.add_kitchen("Walls", 2, 0, [(60, "Fridge")])
        with self.assertRaises(HPError):
            self.hp.add_kitchen("Walls", 2, 0, [60], wall_modules=[(60, "Oven")])

    def test_wider_module_moves_the_rest(self):
        hp = self.hp
        x2 = self.obj(self.cab[2]).location.x
        r = hp.set_part(self.cab[1], width_cm=80)
        self.assertEqual(r["cabinet"]["width_cm"], 80.0)
        self.assertAlmostEqual(self.obj(self.cab[2]).location.x, x2 + 0.2, places=4)
        self.assertEqual(hp.kitchen_info("Kitchen · Room")["length_cm"], 300.0)
        self.assertAlmostEqual(evaluated(self.obj(self.k["worktop_object"]))[1][0] -
                               evaluated(self.obj(self.k["worktop_object"]))[0][0], 3.0, places=4)
        hp.set_part(self.cab[4], type="Drawers", count=4)
        self.assertEqual(hp.kitchen_info(self.cab[4])["modules"][4]["type"], "Drawers")
        with self.assertRaises(HPError):
            hp.set_part(self.cab[0], width_cm=150)               # runs past the end of the wall
        self.assertEqual(hp.kitchen_info("Kitchen · Room")["length_cm"], 300.0)

    def test_house_styles(self):
        hp = self.hp
        flat = evaluated(self.obj(self.cab[0]))[2]
        r = hp.set_style("Kitchen", front_style="Shaker", handle="Knob", plinth_cm=10)
        self.assertEqual((r["kind"], r["parts"]), ("cabinet", 9))
        self.assertGreater(evaluated(self.obj(self.cab[0]))[2], flat)
        top = self.obj(self.k["worktop_object"])
        self.assertAlmostEqual(evaluated(top)[0][2], 0.90, places=4)     # the worktop follows the plinth
        r = hp.set_style("Worktop", thickness_cm=3.0, material="MAT Kitchen Carcass")
        self.assertEqual(r["kind"], "worktop")
        self.assertAlmostEqual(evaluated(top)[1][2], 0.93, places=4)
        hp.set_part(self.cab[2], handle="None")                          # this cabinet only
        self.assertEqual(hp.part_info(self.cab[2])["cabinet"]["own_values"], {"handle": "None"})
        self.assertEqual(hp.part_info(self.cab[0])["cabinet"]["values"]["handle"], "Knob")
        with self.assertRaises(HPError):
            hp.set_style("Kitchen", front_style="Gothic")

    def test_furniture_collides_with_the_kitchen(self):
        hp = self.hp
        r = hp.place_product("Chair", "Room", (45, 50, 85), location_cm=(100, 70))
        hits = hp.collisions(r["object"])[0]["collides_with"]
        self.assertEqual(hits[0]["kind"], "fixture")
        self.assertTrue(hp.move_furniture(r["object"], y_cm=150)["moved"])

    def test_warnings(self):
        hp = self.hp
        hp.add_window("Walls", 0, 150, width_cm=100, height_cm=120, sill_cm=85)
        w = hp.kitchen_info("Kitchen · Room")["warnings"]
        self.assertTrue(any(x.startswith("Base cabinet 2") for x in w), w)
        self.assertTrue(any(x.startswith("Wall cabinet 2") for x in w), w)

    def test_remove(self):
        hp = self.hp
        n = len(bpy.data.objects)
        hp.remove_kitchen("Kitchen · Room")
        self.assertEqual(len(bpy.data.objects), n - 10)
        self.assertEqual(hp.kitchens_list(), [])

    def test_wall_between_two_rooms_needs_the_room(self):
        hp = self.hp
        hp.draw_walls([[200, 0], [200, 300]], thickness_cm=10, name="Middle wall")
        hp.add_room("Left", [[0, 0], [195, 0], [195, 300], [0, 300]])
        hp.add_room("Right", [[205, 0], [400, 0], [400, 300], [205, 300]])
        with self.assertRaises(HPError):
            hp.add_kitchen("Middle wall", 0, 200, [60])
        k = hp.add_kitchen("Middle wall", 0, 200, [60], room="Right")
        self.assertGreater(bpy.data.objects[k["modules"][0]["object"]].location.x, 2.0)

    def test_panel(self):
        hp = self.hp
        bpy.context.view_layer.objects.active = self.obj(self.cab[0])
        self.assertEqual(bpy.ops.home_planner.edit_cabinet(width_cm=80, type="Drawers", count=2, front_style="Shaker",
                                                           handle="Bar", scope="THIS"), {"FINISHED"})
        self.assertEqual(hp.kitchen_info("Kitchen · Room")["modules"][0]["width_cm"], 80.0)
        self.assertEqual(hp.part_info(self.cab[1])["cabinet"]["values"]["front_style"], "Flat")
        hp.create_material("Sage", "#8fa58c", 0.4)
        bpy.ops.home_planner.kitchen_material(target="FRONT", material="MAT Sage")
        self.assertEqual(hp.part_info(self.cab[3])["cabinet"]["values"]["front_material"], "MAT Sage")
        bpy.ops.home_planner.kitchen_material(target="WORKTOP", material="MAT Sage")
        self.assertEqual(hp.part_info(self.k["worktop_object"])["worktop"]["values"]["material"], "MAT Sage")
