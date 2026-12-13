# SPDX-License-Identifier: GPL-3.0-or-later
import os
import tempfile

import bpy

from helpers import SceneTest, empty_scene
from home_planner import products
from home_planner.util import HPError

TMP = tempfile.mkdtemp(prefix="hp_test_")


def make_model(path, w, d, h, scale=1.0):
    """Two-part chair-like model (seat + back) exported as glTF. Sizes in cm."""
    empty_scene()
    s = 0.01 * scale

    def box(name, x0, x1, y0, y1, z0, z1):
        me = bpy.data.meshes.new(name)
        v = [(x, y, z) for z in (z0 * s, z1 * s) for y in (y0 * s, y1 * s) for x in (x0 * s, x1 * s)]
        me.from_pydata(v, [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        return o
    seat = box("seat", 0, w, 0, d, 0, h * 0.5)
    back = box("back", 0, w, d * 0.8, d, h * 0.5, h)
    root = bpy.data.objects.new("root", None)
    bpy.context.scene.collection.objects.link(root)
    seat.parent = back.parent = root
    root.location = (3, 2, 1)       # model not at origin on purpose
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB")
    empty_scene()
    return path


class ProductTest(SceneTest):
    def test_compare_size(self):
        c = products.compare_size([80.2, 90.4, 70], [80, 90, 70])
        self.assertEqual(c["status"], "model ok")
        c = products.compare_size([8000, 9000, 7000], [80, 90, 70])
        self.assertEqual(c["unit_factor"], 100.0)
        self.assertEqual(c["status"], "model ok")
        c = products.compare_size([90, 80, 70], [80, 90, 70])
        self.assertTrue(c["swapped"])
        c = products.compare_size([80, 90, 75], [80, 90, 70])
        self.assertEqual(c["status"], "model deviates")
        self.assertTrue(any("height" in f for f in c["flags"]))
        c = products.compare_size([80, 90, 75], [80, 0, 0])
        self.assertEqual(c["status"], "model ok")

    def test_place_model(self):
        p = make_model(os.path.join(TMP, "chair.glb"), 80, 90, 70)
        r = self.hp.place_product("Test chair", "Living Room", (80, 90, 70), model_path=p,
                                  location_cm=(100, 50), rotation_deg=30, source_url="https://example.com/chair")
        self.assertEqual(r["status"], "model ok", r)
        o = bpy.data.objects["Test chair · Living Room"]
        self.assertEqual(len([x for x in bpy.data.objects if x.type == "MESH"]), 1)  # parts merged
        self.assertIn(o.name, bpy.data.collections["Furniture · Living Room"].objects)
        self.assertEqual(tuple(o.lock_location), (False, False, True))
        self.assertAlmostEqual(o.location.x, 1.0, places=4)
        self.assertAlmostEqual(min(v.co.z for v in o.data.vertices), 0.0, places=4)
        # second copy reuses the mesh
        r2 = self.hp.place_product("Test chair", "Living Room", (80, 90, 70), model_path=p, location_cm=(300, 50))
        self.assertEqual(r2["object"], "Test chair · Living Room · 2")
        self.assertIs(bpy.data.objects[r2["object"]].data, o.data)

    def test_place_model_units_and_deviation(self):
        p = make_model(os.path.join(TMP, "chair_cm.glb"), 80, 90, 70, scale=100)
        r = self.hp.place_product("Big chair", "Hall", (80, 90, 70), model_path=p)
        self.assertEqual(r["status"], "model ok", r)
        self.assertTrue(any("units" in f for f in r["flags"]))
        p = make_model(os.path.join(TMP, "chair_tall.glb"), 80, 90, 80)
        r = self.hp.place_product("Tall chair", "Hall", (80, 90, 70), model_path=p)
        self.assertEqual(r["status"], "model deviates")
        self.assertTrue(any("height differs by +10.0" in f for f in r["flags"]), r["flags"])

    def test_size_box(self):
        r = self.hp.place_product("KALLAX shelf 77x147", "Office", (77, 39, 147), location_cm=(50, 20))
        self.assertEqual(r["status"], "size box")
        o = bpy.data.objects[r["object"]]
        self.assertEqual(self.hp.size(o.name)["size_cm"], [77.0, 39.0, 147.0])
        labels = [c for c in o.children if c.type == "FONT"]
        self.assertEqual(len(labels), 1)
        self.assertEqual(labels[0].data.body, "KALLAX shelf 77x147")
        with self.assertRaises(HPError):
            self.hp.place_product("Nothing")


class FurnitureTest(SceneTest):
    def setUp(self):
        super().setUp()
        hp = self.hp
        hp.draw_walls([[0, 0], [400, 0], [400, 300], [0, 300]], thickness_cm=10, closed=True, align="left",
                      name="Walls")
        hp.add_room("Room", [[0, 0], [400, 0], [400, 300], [0, 300]])
        hp.place_product("Bed", "Room", (160, 200, 50), location_cm=(100, 120))
        hp.place_product("Desk", "Room", (120, 60, 75), location_cm=(320, 40))

    def test_no_collision_initially(self):
        self.assertEqual(self.hp.collisions(), [])

    def test_move_blocked_by_furniture(self):
        r = self.hp.move_furniture("Bed · Room", x_cm=250)
        self.assertFalse(r["moved"])
        self.assertEqual(r["collisions"][0]["with"], "Desk · Room")
        self.assertAlmostEqual(r["location_cm"][0], 100)

    def test_move_blocked_by_wall(self):
        r = self.hp.move_furniture("Bed · Room", x_cm=50)        # bed is 160 wide: 50-80 < 0
        self.assertFalse(r["moved"])
        self.assertEqual(r["collisions"][0]["kind"], "wall")

    def test_move_and_turn(self):
        r = self.hp.move_furniture("Bed · Room", x_cm=110, y_cm=150)
        self.assertTrue(r["moved"], r)
        r = self.hp.move_furniture("Bed · Room", turn_deg=90)    # 200 long now along x: 10..210, fits
        self.assertTrue(r["moved"], r)
        self.assertAlmostEqual(r["rotation_deg"], 90)
        r = self.hp.move_furniture("Bed · Room", x_cm=330, allow_collision=True)
        self.assertTrue(r["moved"])
        self.assertTrue(r["collisions"])

    def test_touching_is_fine(self):
        r = self.hp.move_furniture("Bed · Room", x_cm=80, y_cm=100)  # left edge exactly on the wall face
        self.assertTrue(r["moved"], r)

    def test_gap_and_distance(self):
        self.assertAlmostEqual(self.hp.gap("Bed · Room", "Desk · Room")["gap_cm"], 80.0)
        self.assertEqual(self.hp.distance([0, 0, 0], [300, 400, 0])["distance_cm"], 500.0)

    def test_door_lets_furniture_through_only_in_the_hole(self):
        # a 90 cm door in the bottom wall from x=150; a 60 cm deep cabinet pushed into the doorway
        self.hp.add_opening("Walls", 0, 150, 90, 210)
        self.hp.place_product("Cabinet", "Room", (80, 60, 100), location_cm=(195, -15))
        hits = self.hp.collisions("Cabinet · Room")
        self.assertEqual(hits, [])
        r = self.hp.move_furniture("Cabinet · Room", x_cm=120)
        self.assertFalse(r["moved"])


class PieceTest(SceneTest):
    """A click on a part moves its whole piece; things in furniture collections move without a
    'make movable' step; walls, pictures and the rest never do."""

    def test_piece_of_a_click(self):
        from home_planner import furniture
        sc = bpy.context.scene

        def col(name, parent=None):
            c = bpy.data.collections.new(name)
            (parent or sc.collection).children.link(c)
            return c

        def mesh(name, c, parent=None):
            o = bpy.data.objects.new(name, bpy.data.meshes.new(name))
            c.objects.link(o)
            o.parent = parent
            return o

        moebler = col("Möbler · Vardagsrum")
        group = bpy.data.objects.new("Matgrupp", None)
        moebler.objects.link(group)
        chair = mesh("Stol", moebler, group)
        plant = mesh("Monstera", col("Växter · Vardagsrum"))
        wall = mesh("Vägg", col("Väggar"))
        art = mesh("Tavla", col("Tavlor", moebler))
        door = mesh("Dörr", moebler)
        door["hp_kind"] = "door"
        self.assertIs(furniture.piece(chair), group)          # the whole group, not one chair
        self.assertIs(furniture.piece(plant), plant)
        for o in (wall, art, door, None):
            self.assertIsNone(furniture.piece(o))
        furniture.make_movable(group)
        self.assertTrue(furniture.movable(group))
        self.assertEqual(tuple(group.lock_location), (False, False, True))
        self.assertIs(furniture.piece(chair), group)
