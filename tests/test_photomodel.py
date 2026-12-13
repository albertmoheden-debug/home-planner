# SPDX-License-Identifier: GPL-3.0-or-later
"""Furniture modelled from a photo: parts in a draft, exact size, one product, a check picture."""
import os
import tempfile

import bpy

from helpers import SceneTest
from home_planner.util import HPError


def size_cm(o):
    xs = [v.co.x for v in o.data.vertices]
    ys = [v.co.y for v in o.data.vertices]
    zs = [v.co.z for v in o.data.vertices]
    return [round((max(a) - min(a)) * 100, 1) for a in (xs, ys, zs)]


class PhotoModelTest(SceneTest):
    def build_stool(self, size=(40, 40, 45)):
        hp = self.hp
        hp.start_photo_model("Stool", size_cm=size)
        oak = hp.photo_material("Stool oak", "wood", hex="#b08a5a")
        felt = hp.photo_material("Stool felt", "fabric", rgb=(90, 100, 110))
        hp.part_board("Stool", "Seat", 38, 38, 3, (0, 0, 40), oak, corner_radius_cm=4)
        hp.part_cushion("Stool", "Pad", (34, 34, 4), (0, 0, 43), felt)
        for i, (x, y) in enumerate(((-15, -15), (15, -15), (15, 15), (-15, 15))):
            hp.part_post("Stool", "Leg %d" % (i + 1), (x * 1.1, y * 1.1, 0), (x, y, 40), 3.5, oak, width_to_cm=3)
        return oak, felt

    def test_parts_and_info(self):
        hp = self.hp
        self.build_stool()
        info = hp.photo_model_info("Stool")
        self.assertEqual(len(info["parts"]), 6)
        self.assertIn("Stool · Seat", [p["part"] for p in info["parts"]])
        self.assertEqual(hp.photo_models(), ["Stool"])
        # a part with the same name replaces the old one
        hp.part_board("Stool", "Seat", 36, 36, 3, (0, 0, 40), "MAT Stool oak")
        self.assertEqual(len(hp.photo_model_info("Stool")["parts"]), 6)
        hp.remove_part("Stool", "Pad")
        self.assertEqual(len(hp.photo_model_info("Stool")["parts"]), 5)
        with self.assertRaises(HPError):
            hp.start_photo_model("Stool")
        hp.start_photo_model("Stool", restart=True)
        self.assertEqual(hp.photo_model_info("Stool")["parts"], [])

    def test_shapes(self):
        hp = self.hp
        hp.start_photo_model("Lamp")
        r = hp.part_bowl("Lamp", "Shade", 40, 25, (0, 0, 120), None, shape="shade", foot_diameter_cm=30)
        self.assertAlmostEqual(r["size_cm"][0], 40, delta=0.5)
        self.assertAlmostEqual(r["size_cm"][2], 25, delta=0.2)
        r = hp.part_bowl("Lamp", "Bowl", 30, 12, (0, 0, 0))
        self.assertAlmostEqual(r["size_cm"][0], 30, delta=0.5)
        r = hp.part_lathe("Lamp", "Base", [(0, 0), (12, 0), (10, 3), (2, 4), (0, 4)], (0, 0, 0))
        self.assertAlmostEqual(r["top_cm"], 4, delta=0.1)
        r = hp.part_tube("Lamp", "Arm", [(0, 0, 4), (0, 0, 80), (20, 0, 110)], 2)
        self.assertAlmostEqual(r["top_cm"], 111, delta=1.5)
        r = hp.part_post("Lamp", "Rod", (0, 0, 0), (0, 0, 50), 2, square=True)
        self.assertAlmostEqual(r["size_cm"][0], 2, delta=0.05)
        r = hp.part_box("Lamp", "Block", (10, 6, 4), (30, 0, 0), rotation_deg=90)
        self.assertAlmostEqual(r["size_cm"][0], 6, delta=0.05)
        r = hp.part_board("Lamp", "Disc", 30, 30, 2, (0, 0, 0), shape="oval")
        self.assertAlmostEqual(r["size_cm"][1], 30, delta=0.1)
        r = hp.part_board("Lamp", "Door", 40, 60, 2, (0, -20, 10), rotation_deg=(90, 0, 0))
        self.assertAlmostEqual(r["bottom_cm"], 10, delta=0.05)
        self.assertAlmostEqual(r["top_cm"], 70, delta=0.05)
        self.assertAlmostEqual(r["size_cm"][1], 2, delta=0.05)
        with self.assertRaises(HPError):
            hp.part_board("Nope", "Seat", 30, 30, 2)

    def test_materials(self):
        hp = self.hp
        r = hp.photo_material("Chair oak", "wood", hex="#b08a5a")
        self.assertTrue(r["approximate"])
        m = bpy.data.materials[r["material"]]
        self.assertTrue(any(n.type == "TEX_NOISE" for n in m.node_tree.nodes))
        r = hp.photo_material("Chair steel", "metal", hex="#9aa0a6")
        self.assertEqual(bpy.data.materials[r["material"]].metallic, 1.0)
        # calling again rebuilds, without piling up nodes
        hp.photo_material("Chair oak", "wood", hex="#a07a4a")
        hp.photo_material("Chair oak", "wood", hex="#a07a4a")
        m = bpy.data.materials["MAT Chair oak"]
        self.assertEqual(sum(n.type == "TEX_NOISE" for n in m.node_tree.nodes), 1)
        with self.assertRaises(HPError):
            hp.photo_material("x", "glass", hex="#ffffff")
        with self.assertRaises(HPError):
            hp.photo_material("x", "wood")

    def test_fit_group_to_size(self):
        hp = self.hp
        self.build_stool(size=(40, 40, 45))
        r = hp.fit_group_to_size("Stool")
        for a, b in zip(r["after_cm"], (40, 40, 45)):
            self.assertAlmostEqual(a, b, delta=0.15)
        r = hp.fit_group_to_size("Stool", (60, 0, 45))
        self.assertAlmostEqual(r["after_cm"][0], 60, delta=0.15)
        self.assertAlmostEqual(r["after_cm"][1], 40, delta=0.15)
        self.assertTrue(r["warnings"])

    def test_finish_is_a_product(self):
        hp = self.hp
        hp.draw_walls([[0, 0], [400, 0], [400, 300], [0, 300]], thickness_cm=10, closed=True, align="left")
        hp.add_room("Hall", [[0, 0], [400, 0], [400, 300], [0, 300]])
        self.build_stool(size=(42, 41, 46))
        r = hp.finish_photo_model("Stool", room="Hall", location_cm=(100, 100), rotation_deg=30)
        o = bpy.data.objects[r["object"]]
        self.assertEqual(o.name, "Stool · Hall")
        self.assertEqual(r["status"], "model from photo")
        for a, b in zip(size_cm(o), (42, 41, 46)):
            self.assertAlmostEqual(a, b, delta=0.1)
        self.assertIn("Stool · Hall", [p["object"] for p in hp.products_list("Hall")])
        self.assertTrue(o.lock_location[2])
        self.assertEqual(len(o.data.materials), 2)
        self.assertIsNone(bpy.data.collections.get("Photo Model · Stool"))
        self.assertEqual(hp.photo_models(), [])
        hp.move_furniture("Stool · Hall", 200, 150)
        self.assertAlmostEqual(o.location.x, 2.0, places=3)

    def test_keep_draft(self):
        hp = self.hp
        self.build_stool()
        r = hp.finish_photo_model("Stool", keep_draft=True)
        self.assertTrue(r["draft_kept"])
        self.assertEqual(hp.photo_models(), ["Stool"])
        part = bpy.data.objects["Stool · Seat"]
        self.assertTrue(part.hide_render)

    def test_size_from_photo(self):
        r = self.hp.size_from_photo([[100, 500], [300, 500]], 50, {"width": [[80, 520], [480, 520]],
                                                                   "height": [[80, 520], [80, 120]]})
        self.assertEqual(r["cm"], {"width": 100.0, "height": 100.0})
        self.assertIn("Approximate", r["note"])

    def test_compare_with_photo(self):
        hp = self.hp
        d = tempfile.mkdtemp()
        photo = os.path.join(d, "photo.png")
        img = bpy.data.images.new("photo", 300, 200)
        img.pixels.foreach_set([0.5] * (300 * 200 * 4))
        img.filepath_raw = photo
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
        before = {o.name for o in bpy.data.objects}
        hp.start_photo_model("Stool", photo_path=photo, size_cm=(40, 40, 45))
        hp.part_box("Stool", "Block", (40, 40, 45))
        out = os.path.join(d, "check.png")
        r = hp.compare_with_photo("Stool", out, resolution_px=200)
        self.assertTrue(os.path.isfile(out))
        img = bpy.data.images.load(out)
        self.assertEqual(tuple(img.size), (300 + 12 + 200, 200))
        bpy.data.images.remove(img)
        self.assertIn("Left: the photo", r["note"])
        self.assertEqual({o.name for o in bpy.data.objects} - before, {"Stool · Block"})
        o = bpy.data.objects[hp.finish_photo_model("Stool")["object"]]
        r = hp.compare_with_photo(o.name, os.path.join(d, "check2.png"), view="front", resolution_px=120)
        self.assertTrue(os.path.isfile(r["image"]))
