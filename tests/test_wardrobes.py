# SPDX-License-Identifier: GPL-3.0-or-later
"""Wardrobes: frames along a wall, interiors, hinged and sliding doors, styles, collisions, panel."""
import bpy

from helpers import SceneTest
from home_planner.util import HPError
from test_doors import evaluated


class WardrobeTest(SceneTest):
    def setUp(self):
        super().setUp()
        hp = self.hp
        # room inside 0..400 x 0..300, walls 10 cm outside it, 250 cm high
        hp.draw_walls([[0, 0], [400, 0], [400, 300], [0, 300]], thickness_cm=10, height_cm=250, closed=True,
                      align="left", name="Walls")
        hp.add_room("Bedroom", [[0, 0], [400, 0], [400, 300], [0, 300]])
        self.w = hp.add_wardrobe("Walls", 0, 50, [100, (50, "Shelves", 5), (100, "Drawers")])
        self.frames = [m["object"] for m in self.w["modules"]]

    def obj(self, name):
        return bpy.data.objects[name]

    def test_frames_along_the_wall(self):
        w = self.w
        self.assertEqual(w["wardrobe"], "Wardrobe · Bedroom")
        self.assertEqual((w["length_cm"], w["doors"], w["warnings"]), (250.0, "Hinged", []))
        f0 = self.obj(self.frames[0])
        self.assertAlmostEqual(f0.location.x, 1.0, places=4)
        lo, hi, _, mats = evaluated(f0)
        self.assertAlmostEqual(hi[0] - lo[0], 1.0, places=3)
        self.assertAlmostEqual(lo[1], 0.0, places=4)
        self.assertAlmostEqual(hi[2], 2.01, places=4)
        self.assertLess(hi[1], 0.58 + 0.04)                    # doors within the depth, handles in front
        self.assertIn("MAT Kitchen Steel", mats)               # the rail and the handles

    def test_interiors_and_doors(self):
        hp = self.hp
        rail = evaluated(self.obj(self.frames[0]))[2]
        hp.set_part(self.frames[0], interior="Shelves", shelves=6)
        self.assertGreater(evaluated(self.obj(self.frames[0]))[2], rail)
        self.assertEqual(hp.part_info(self.frames[0])["wardrobe"]["interior"], "Shelves")
        hp.set_part(self.frames[0], open_angle_deg=90)
        lo, hi, _, _ = evaluated(self.obj(self.frames[0]))
        self.assertGreater(hi[1], 1.0)                         # the doors open into the room
        with self.assertRaises(HPError):
            hp.set_part(self.frames[0], interior="Shoe rack")

    def test_sliding_doors(self):
        hp = self.hp
        w = hp.set_wardrobe("Wardrobe · Bedroom", doors="Sliding")
        s = self.obj(w["sliding_doors_object"])
        self.assertEqual(s.name, "Sliding doors · Bedroom")
        lo, hi, _, mats = evaluated(s)
        self.assertAlmostEqual(hi[0] - lo[0], 2.5 + 0.02, places=3)     # panels overlap a little
        self.assertGreater(lo[1], 0.579)                                 # in front of the frames
        self.assertEqual(mats, ["MAT Wardrobe Aluminium", "MAT Wardrobe White"])
        right = hi[0]
        hp.set_part(s.name, open=1.0)
        self.assertLess(evaluated(s)[1][0], right - 1.0)                 # the front panel slid over the back one
        self.assertEqual(hp.wardrobe_info(s.name)["depth_with_doors_cm"], 66.0)
        hp.set_wardrobe("Wardrobe · Bedroom", doors="Hinged")
        self.assertNotIn("Sliding doors · Bedroom", bpy.data.objects)

    def test_wider_frame_moves_the_rest(self):
        hp = self.hp
        x2 = self.obj(self.frames[2]).location.x
        hp.set_part(self.frames[1], width_cm=75)
        self.assertAlmostEqual(self.obj(self.frames[2]).location.x, x2 + 0.25, places=4)
        with self.assertRaises(HPError):
            hp.set_wardrobe("Wardrobe · Bedroom", offset_cm=200)     # runs past the end of the wall

    def test_styles(self):
        hp = self.hp
        flat = evaluated(self.obj(self.frames[0]))[2]
        r = hp.set_style("Wardrobes", front_style="Shaker", handle="Knob")
        self.assertEqual((r["kind"], r["parts"]), ("wardrobe", 3))
        self.assertGreater(evaluated(self.obj(self.frames[0]))[2], flat)
        hp.set_wardrobe("Wardrobe · Bedroom", doors="Sliding")
        hp.create_material("Mirror", "#dde3e6", 0.02)
        self.assertEqual(hp.set_style("Sliding doors", panel_material="MAT Mirror")["kind"], "sliding_doors")
        self.assertIn("MAT Mirror", evaluated(self.obj("Sliding doors · Bedroom"))[3])

    def test_collisions_and_warnings(self):
        hp = self.hp
        r = hp.place_product("Chair", "Bedroom", (45, 50, 85), location_cm=(100, 60))
        self.assertEqual(hp.collisions(r["object"])[0]["collides_with"][0]["kind"], "fixture")
        hp.add_window("Walls", 0, 260, width_cm=60, height_cm=60, sill_cm=150)
        self.assertTrue(hp.wardrobe_info("Wardrobe · Bedroom")["warnings"])

    def test_hidden_wardrobe_does_not_collide(self):
        hp = self.hp
        r = hp.place_product("Chair", "Bedroom", (45, 50, 85), location_cm=(100, 60))
        for name in self.w["objects"]:
            self.obj(name).hide_set(True)
        self.assertEqual(hp.collisions(r["object"]), [])

    def test_panel(self):
        hp = self.hp
        bpy.context.view_layer.objects.active = self.obj(self.frames[0])
        self.assertEqual(bpy.ops.home_planner.edit_wardrobe(width_cm=75, interior="Drawers", shelves=4,
                                                            doors="Sliding"), {"FINISHED"})
        w = hp.wardrobe_info("Wardrobe · Bedroom")
        self.assertEqual((w["modules"][0]["width_cm"], w["modules"][0]["interior"], w["doors"]),
                         (75.0, "Drawers", "Sliding"))

    def test_remove(self):
        n = len(bpy.data.objects)
        self.hp.remove_wardrobe("Wardrobe · Bedroom")
        self.assertEqual(len(bpy.data.objects), n - 3)
