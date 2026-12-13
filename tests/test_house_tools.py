# SPDX-License-Identifier: GPL-3.0-or-later
"""new_house, openings placed by a point (at_cm), and room sizes for control measurements."""
import os
import tempfile

import bpy

from helpers import SceneTest
from home_planner.util import HPError


class HouseToolsTest(SceneTest):
    def setUp(self):
        super().setUp()
        hp = self.hp
        # drawn right to left on purpose: segment 0 runs from (400, 0) to (0, 0)
        hp.draw_walls([[400, 0], [0, 0], [0, 300], [400, 300]], thickness_cm=10, closed=True, align="left",
                      name="Walls")
        hp.add_room("Room", [[0, 0], [400, 0], [400, 300], [0, 300]])

    def test_locate_and_at_cm(self):
        hp = self.hp
        r = hp.locate_on_wall("Walls", (100, -5))
        self.assertEqual((r["segment"], r["along_cm"]), (0, 300.0))      # 300 cm from (400, 0)
        d = hp.add_door("Walls", at_cm=(100, -5), width_cm=90, opens_into="Room")
        self.assertEqual((d["segment"], d["offset_cm"]), (0, 255.0))
        self.assertAlmostEqual(bpy.data.objects[d["object"]].location.x, 1.0, places=4)
        w = hp.add_window("Walls", at_cm=(-5, 150), width_cm=100, sill_cm=90)
        self.assertEqual(w["segment"], 1)
        o = hp.add_opening("Walls", at_cm=(300, 305), width_cm=80, height_cm=210, kind="passage")
        self.assertEqual(o["openings"], 3)
        with self.assertRaises(HPError):
            hp.add_door("Walls", at_cm=(200, 150))                        # the middle of the room
        with self.assertRaises(HPError):
            hp.add_door("Walls")                                          # no position at all

    def test_room_size(self):
        r = self.hp.size("Room")
        self.assertEqual(r["size_cm"], [400.0, 300.0])

    def test_new_house(self):
        hp = self.hp
        path = os.path.join(tempfile.mkdtemp(), "My House", "My House.blend")
        with self.assertRaises(HPError):
            hp.new_house(path)                                            # walls from setUp are open
        r = hp.new_house(path, discard_open=True)
        self.assertTrue(os.path.isfile(r["file"]))
        self.assertEqual(bpy.data.filepath, os.path.abspath(path))
        self.assertEqual(len(bpy.data.objects), 0)
        self.assertEqual(bpy.context.scene.unit_settings.length_unit, "CENTIMETERS")
        with self.assertRaises(HPError):
            hp.new_house(path)                                            # exists already
        hp.draw_walls([[0, 0], [100, 0]], name="W")
        with self.assertRaises(HPError):
            hp.new_house(path, overwrite=True)                            # something is built
        hp.new_house(path, overwrite=True, discard_open=True)
        self.assertEqual(len(bpy.data.objects), 0)
