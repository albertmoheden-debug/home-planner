# SPDX-License-Identifier: GPL-3.0-or-later
"""The example house builds with the public commands and every command works on it."""
import os
import sys
import tempfile
import unittest

import bpy

from helpers import ROOT

sys.path.insert(0, os.path.join(ROOT, "examples"))
import build_example_house  # noqa: E402


class ExampleHouseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = os.path.join(tempfile.mkdtemp(), "example_house.blend")
        cls.report = build_example_house.build(cls.out)
        import home_planner.api as hp
        cls.hp = hp

    def test_built_and_saved(self):
        self.assertTrue(os.path.isfile(self.out))
        d = self.report["describe"]
        self.assertEqual(sorted(r["room"] for r in d["rooms"]), ["Bathroom", "Bedroom", "Hall", "Living Room"])
        self.assertEqual(len(d["selectors"]), 1)
        self.assertEqual(len(d["surfaces"]), 0)
        self.assertEqual(self.report["kitchen"], "Kitchen · Living Room")
        self.assertEqual(self.report["wardrobes"], ["Wardrobe · Bedroom", "Wardrobe · Bedroom · 2"])
        self.assertEqual(len(d["cameras"]), 5)
        self.assertEqual(self.report["collisions"], [])
        self.assertEqual(len(self.report["doors"]), 4)
        self.assertEqual(len(self.report["windows"]), 4)
        self.assertEqual(len(self.report["skirting"]), 4)
        self.assertEqual(len(self.report["ceiling_trim"]), 1)
        self.assertEqual(sorted({bpy.data.objects[w].get("hp_room") for w in self.report["windows"]}),
                         ["Bathroom", "Bedroom", "Living Room"])
        self.assertEqual(self.report["table"]["status"], "model ok")
        self.assertEqual(len([o for o in bpy.data.objects if o.name.startswith("Dining chair")]), 4)

    def test_commands_on_the_house(self):
        hp = self.hp
        bpy.ops.wm.open_mainfile(filepath=self.out)
        self.assertEqual(hp.check_names()["problems"], [])
        self.assertEqual(hp.check()["issues"], [])                 # doors match their openings after reopening
        self.assertEqual(hp.door_info("Door · Hall")["door"]["house_style"], "Front door")
        self.assertEqual(hp.door_info("Door · Hall")["door"]["values"]["leaf_material"], "MAT Front door green")
        # variants
        sel = "Selector · Wardrobe · Bedroom"
        hp.set_variant(sel, "Sliding doors 200")
        self.assertEqual(hp.wardrobe_info("Wardrobe · Bedroom · 2")["warnings"], [])
        self.assertEqual(hp.collisions(), [])
        self.assertFalse(bpy.data.objects["Sliding doors · Bedroom"].hide_viewport)
        self.assertTrue(bpy.data.objects["Wardrobe · Bedroom"].hide_viewport)
        from home_planner import wardrobes
        self.assertEqual([f[3] for f in wardrobes.fixtures()], ["Wardrobe · Bedroom · 3", "Wardrobe · Bedroom · 4"])
        # materials
        self.assertEqual(bpy.data.objects["Floor · Bathroom"].material_slots[0].material.name, "MAT Grey stone floor")
        hp.set_room_surface("floor", "MAT Grey stone floor")              # the whole house
        self.assertEqual(bpy.data.objects["Floor · Bedroom"].material_slots[0].material.name, "MAT Grey stone floor")
        self.assertTrue(hp.room_surfaces("Living Room")["rooms"][0]["walls"]["approximate"])   # an NCS colour
        # moving furniture: into the wall is refused, a free spot is fine
        r = hp.move_furniture("3-seat sofa · Living Room", x_cm=520)
        self.assertFalse(r["moved"])
        r = hp.move_furniture("3-seat sofa · Living Room", dy_cm=40)
        self.assertTrue(r["moved"], r)
        # measuring: the living room is 524 cm wide inside (30..554)
        self.assertEqual(hp.distance([30, 400, 0], [554, 400, 0])["distance_cm"], 524.0)
        self.assertGreater(hp.gap("Dining table 160 · Living Room", "3-seat sofa · Living Room")["gap_cm"], 80)
        # groups
        hp.show("Bedroom", False)
        self.assertFalse(bpy.data.objects["Double bed 160 · Bedroom"].visible_get())
        hp.show("Bedroom", True)
        # cameras
        self.assertEqual(hp.view_camera("Camera · Bedroom")["object"], "Camera · Bedroom")
