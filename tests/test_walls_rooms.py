# SPDX-License-Identifier: GPL-3.0-or-later
import bpy

from helpers import SceneTest
from home_planner.util import HPError


class WallsTest(SceneTest):
    def test_closed_walls_and_room(self):
        hp = self.hp
        r = hp.draw_walls([[0, 0], [400, 0], [400, 300], [0, 300]], thickness_cm=10, closed=True, align="left",
                          name="Outer walls")
        self.assertEqual(r["object"], "Outer walls")
        self.assertAlmostEqual(r["segments"][0]["left_face"], 400)
        o = bpy.data.objects["Outer walls"]
        self.assertIn(o.name, bpy.data.collections["Walls"].objects)
        xs = [v.co.x for v in o.data.vertices]
        self.assertAlmostEqual(min(xs) * 100, -10, places=3)
        self.assertAlmostEqual(max(xs) * 100, 410, places=3)
        self.assertAlmostEqual(max(v.co.z for v in o.data.vertices) * 100, 240, places=3)
        room = hp.add_room("Bedroom", [[0, 0], [400, 0], [400, 300], [0, 300]])
        self.assertAlmostEqual(room["area_m2"], 12.0)
        self.assertIn("Floor · Bedroom", bpy.data.collections["Room · Bedroom"].objects)
        self.assertEqual(hp.rooms()[0]["room"], "Bedroom")

    def test_openings(self):
        hp = self.hp
        hp.draw_walls([[0, 0], [500, 0]], thickness_cm=12, name="Wall")
        hp.add_opening("Wall", 0, 100, 90, 210)
        r = hp.add_opening("Wall", 0, 300, 120, 120, sill_cm=90, kind="window")
        self.assertEqual(r["openings"], 2)
        self.assertEqual(len(bpy.data.objects["Wall"].data.polygons), 6 * 6)
        with self.assertRaises(HPError):
            hp.add_opening("Wall", 0, 450, 90, 210)       # runs past the end
        with self.assertRaises(HPError):
            hp.add_opening("Wall", 0, 200, 90, 250)       # taller than the wall
        info = hp.wall_info("Wall")
        self.assertEqual(len(info["definition"]["openings"]), 2)

    def test_errors(self):
        with self.assertRaises(HPError):
            self.hp.draw_walls([[0, 0]])
        with self.assertRaises(HPError):
            self.hp.add_room("X", [[0, 0], [1, 1]])
