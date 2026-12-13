# SPDX-License-Identifier: GPL-3.0-or-later
"""Skirting and ceiling trim: the outline, cuts at doors, mitred corners, styles, following doors."""
import bpy

from helpers import SceneTest
from home_planner.util import HPError
from test_doors import evaluated


def points(o):
    bpy.context.view_layer.update()
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    vs = [tuple(round(c, 4) for c in (ev.matrix_world @ v.co)) for v in me.vertices]
    ev.to_mesh_clear()
    return vs


class TrimTest(SceneTest):
    def setUp(self):
        super().setUp()
        hp = self.hp
        # room inside 0..400 x 0..300, walls 10 cm outside it, 240 cm high
        hp.draw_walls([[0, 0], [400, 0], [400, 300], [0, 300]], thickness_cm=10, closed=True, align="left",
                      name="Walls")
        hp.add_room("Room", [[0, 0], [400, 0], [400, 300], [0, 300]])
        self.door = hp.add_door("Walls", 0, 150, opens_into="Room")["object"]

    def skirting(self):
        r = self.hp.add_skirting("Room")
        return bpy.data.objects[r["objects"][0]]

    def test_skirting_runs_round_the_room_and_stops_at_the_door(self):
        o = self.skirting()
        self.assertEqual(o.name, "Skirting · Room")
        info = self.hp.trim_info(o.name)["trim"]
        self.assertEqual(info["pieces"], 5)             # the wall with the door is in two pieces
        # 1400 cm round the room, minus the door (90) and its architraves (3.35 + 0.2 each side)
        self.assertAlmostEqual(info["length_cm"], 1400 - 97.1, delta=0.2)
        lo, hi, _, mats = evaluated(o)
        self.assertAlmostEqual(lo[0], 0.0, places=4)
        self.assertAlmostEqual(hi[0], 4.0, places=4)
        self.assertAlmostEqual(hi[2], 0.07, places=4)
        self.assertEqual(mats, ["MAT Trim White"])
        # mitred corner: the room side of the corner is exactly 1.2 cm in from both walls
        self.assertIn((0.012, 0.012, 0.07), points(o))
        self.assertIn((3.988, 2.988, 0.0), points(o))

    def test_follows_the_door(self):
        o = self.skirting()
        before = self.hp.trim_info(o.name)["trim"]["length_cm"]
        self.hp.set_part(self.door, width_cm=100)
        self.assertAlmostEqual(self.hp.trim_info(o.name)["trim"]["length_cm"], before - 10, delta=0.2)
        self.hp.set_style("Interior doors", architrave_width_cm=8.0)       # wider architraves
        self.assertAlmostEqual(self.hp.trim_info(o.name)["trim"]["length_cm"], before - 10 - 4.8, delta=0.2)
        self.hp.add_door("Walls", 1, 100, opens_into="Room")
        self.assertEqual(self.hp.trim_info(o.name)["trim"]["pieces"], 6)

    def test_windows_cut_only_when_low(self):
        o = self.skirting()
        self.hp.add_window("Walls", 2, 100, width_cm=120, height_cm=120, sill_cm=85)
        self.assertEqual(self.hp.trim_info(o.name)["trim"]["pieces"], 5)
        self.hp.add_window("Walls", 3, 50, width_cm=100, height_cm=200, sill_cm=0)   # a French balcony
        self.assertEqual(self.hp.trim_info(o.name)["trim"]["pieces"], 6)

    def test_ceiling_trim(self):
        r = self.hp.add_ceiling_trim("Room")
        o = bpy.data.objects[r["objects"][0]]
        info = self.hp.trim_info(o.name)["trim"]
        self.assertEqual((info["pieces"], info["ceiling_cm"], info["values"]["profile"]), (4, 240.0, "Stepped"))
        self.assertAlmostEqual(info["length_cm"], 1400, delta=0.1)
        lo, hi, _, _ = evaluated(o)
        self.assertAlmostEqual(hi[2], 2.4, places=4)
        self.assertAlmostEqual(lo[2], 2.4 - 0.045, places=4)
        self.hp.set_part(o.name, ceiling_cm=250)
        self.assertAlmostEqual(evaluated(o)[1][2], 2.5, places=4)

    def test_styles_and_profiles(self):
        hp = self.hp
        o = self.skirting()
        flat = evaluated(o)[2]
        r = hp.set_style("Skirting", profile="Rounded", height_cm=9)
        self.assertEqual((r["kind"], r["parts"]), ("trim", 1))
        lo, hi, n, _ = evaluated(o)
        self.assertAlmostEqual(hi[2], 0.09, places=4)
        self.assertGreater(n, flat)
        hp.set_part(o.name, profile="Stepped")
        self.assertEqual(hp.trim_info(o.name)["trim"]["own_values"], {"profile": "Stepped"})
        hp.reset_part(o.name)
        self.assertEqual(hp.part_info(o.name)["trim"]["values"]["profile"], "Rounded")
        with self.assertRaises(HPError):
            hp.set_style("Skirting", profile="Ogee")

    def test_all_rooms_once(self):
        hp = self.hp
        hp.add_room("Store", [[500, 0], [600, 0], [600, 100], [500, 100]])
        self.assertEqual(len(hp.add_skirting()["objects"]), 2)
        self.assertEqual(hp.add_skirting()["objects"], [])          # every room has skirting already
        with self.assertRaises(HPError):
            hp.add_skirting("Room")

    def test_check_reports_a_missing_room(self):
        o = self.skirting()
        bpy.data.objects.remove(bpy.data.objects["Floor · Room"])
        issues = self.hp.check()["issues"]
        self.assertEqual(issues[0]["object"], o.name)

    def test_panel_operator(self):
        o = self.skirting()
        self.hp.add_room("Store", [[500, 0], [600, 0], [600, 100], [500, 100]])
        other = bpy.data.objects[self.hp.add_skirting("Store")["objects"][0]]
        bpy.context.view_layer.objects.active = o
        self.assertEqual(bpy.ops.home_planner.edit_trim(scope="THIS", profile="Rounded", height_cm=8,
                                                        thickness_cm=1.5), {"FINISHED"})
        self.assertEqual(self.hp.trim_info(other.name)["trim"]["values"]["profile"], "Flat")
        bpy.ops.home_planner.edit_trim(scope="ALL", profile="Stepped", height_cm=10, thickness_cm=1.5)
        self.assertEqual(self.hp.trim_info(other.name)["trim"]["values"]["height_cm"], 10.0)
        self.assertEqual(self.hp.trim_info(o.name)["trim"]["own_values"], {})
