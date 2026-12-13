# SPDX-License-Identifier: GPL-3.0-or-later
"""Colours (hex, RGB, NCS), wallpaper, and floors, walls and ceilings per room with house defaults."""
import os
import tempfile

import bpy

from helpers import SceneTest
from home_planner.util import HPError


def face_materials(o):
    me = o.data
    return [me.materials[p.material_index].name if me.materials[p.material_index] else None for p in me.polygons]


def facing(o, direction):
    """Materials of the vertical faces of o whose normal points along direction ('-x', '+x', ...)."""
    axis = {"x": 0, "y": 1}[direction[1]]
    sign = 1 if direction[0] == "+" else -1
    me = o.data
    return {me.materials[p.material_index].name for p in me.polygons
            if p.normal[axis] * sign > 0.9 and p.area > 0.05}


class FinishesTest(SceneTest):
    def setUp(self):
        super().setUp()
        hp = self.hp
        # two rooms, Left (0..195) and Right (205..400), split by a 10 cm wall at x = 200
        hp.draw_walls([[0, 0], [400, 0], [400, 300], [0, 300]], thickness_cm=10, closed=True, align="left",
                      name="Walls")
        hp.draw_walls([[200, 0], [200, 300]], thickness_cm=10, name="Middle wall")
        hp.add_room("Left", [[0, 0], [195, 0], [195, 300], [0, 300]])
        hp.add_room("Right", [[205, 0], [400, 0], [400, 300], [205, 300]])
        hp.create_color("Blue", hex="#5f7f9f")
        hp.create_color("Green", rgb=(120, 160, 120))
        hp.create_color("Stone", hex="#9c9a94")
        self.mid = bpy.data.objects["Middle wall"]

    def test_colours(self):
        hp = self.hp
        self.assertEqual(hp.ncs_to_hex("NCS S 0500-N"), "#f2f2f2")
        self.assertEqual(hp.ncs_to_hex("2000-N"), "#cccccc")
        r, g, b = (int(hp.ncs_to_hex("S 1050-Y90R")[i:i + 2], 16) for i in (1, 3, 5))
        self.assertTrue(r > g > b, (r, g, b))                     # a red-orange
        r, g, b = (int(hp.ncs_to_hex("NCS S 2030-B")[i:i + 2], 16) for i in (1, 3, 5))
        self.assertTrue(b > r, (r, g, b))                         # a blue
        c = hp.create_color("Kitchen grey", ncs="NCS S 2005-Y20R")
        self.assertTrue(c["approximate"])
        self.assertIn("formula", c["source"])
        self.assertFalse(hp.create_color("Exact", hex="#e8e1d4")["approximate"])
        g = hp.create_color("Guess", hex="#c9b79c", approximate=True, source="description: warm beige")
        self.assertEqual((g["approximate"], g["source"]), (True, "description: warm beige"))
        with self.assertRaises(HPError):
            hp.create_color("Bad", ncs="Y90R")
        with self.assertRaises(HPError):
            hp.create_color("Both", hex="#ffffff", rgb=(1, 2, 3))

    def test_floors_house_and_room(self):
        hp = self.hp
        left, right = bpy.data.objects["Floor · Left"], bpy.data.objects["Floor · Right"]
        built = left.material_slots[0].material.name
        hp.set_room_surface("floor", "MAT Stone")                       # the whole house
        self.assertEqual({left.material_slots[0].material.name, right.material_slots[0].material.name},
                         {"MAT Stone"})
        hp.set_room_surface("floor", "MAT Blue", room="Right")           # one room
        self.assertEqual(right.material_slots[0].material.name, "MAT Blue")
        self.assertEqual(left.material_slots[0].material.name, "MAT Stone")
        s = hp.room_surfaces("Right")["rooms"][0]
        self.assertEqual((s["floor"]["material"], s["floor"]["from"]), ("MAT Blue", "room"))
        self.assertIsNone(s["ceiling"])                                  # this house has no ceilings
        hp.set_room_surface("floor", None, room="Right")                 # follow the house again
        self.assertEqual(right.material_slots[0].material.name, "MAT Stone")
        hp.set_room_surface("floor", None)                               # back to how it was built
        self.assertEqual(left.material_slots[0].material.name, built)
        with self.assertRaises(HPError):
            hp.set_room_surface("floor", "MAT Stone", room="Attic")
        # the floor menu: floors in the house and those chosen for floors; no paint, no knobs
        hp.create_color("Wall paint", hex="#e8e1d4")
        hp.create_material("Knob", "#888888")
        hp.create_color("Grey lino", hex="#999999", use=("floor",))
        floor = hp.surface_choices("floor")["materials"]
        self.assertIn(built, floor)
        self.assertIn("MAT Stone", floor)
        self.assertIn("MAT Grey lino", floor)
        self.assertNotIn("MAT Wall paint", floor)
        self.assertNotIn("MAT Knob", floor)
        self.assertIn("MAT Wall paint", hp.surface_choices("walls")["materials"])
        self.assertNotIn("MAT Knob", hp.surface_choices("walls")["materials"])

    def test_walls_painted_per_side(self):
        hp = self.hp
        hp.set_room_surface("walls", "MAT Blue", room="Left")
        hp.set_room_surface("walls", "MAT Green", room="Right")
        self.assertEqual(facing(self.mid, "-x"), {"MAT Blue"})           # the side in the left room
        self.assertEqual(facing(self.mid, "+x"), {"MAT Green"})
        outer = bpy.data.objects["Walls"]
        self.assertEqual(facing(outer, "+x") & {"MAT Blue", "MAT Green"}, {"MAT Blue"})  # inside face of the west wall
        self.assertNotIn("MAT Blue", facing(outer, "-x"))                # its outside stays as built
        # a door rebuilds the wall; the paint follows
        hp.add_door("Middle wall", 0, 100, opens_into="Right")
        self.mid = bpy.data.objects["Middle wall"]
        self.assertEqual(facing(self.mid, "-x"), {"MAT Blue"})
        # the house default fills rooms without their own value; clearing restores the build
        hp.set_room_surface("walls", None, room="Right")
        self.assertEqual(facing(self.mid, "+x"), {"MAT Wall White"})
        hp.set_room_surface("walls", "MAT Stone")
        self.assertEqual(facing(self.mid, "+x"), {"MAT Stone"})
        hp.set_room_surface("walls", None)
        hp.set_room_surface("walls", None, room="Left")
        self.assertEqual(set(face_materials(self.mid)), {"MAT Wall White"})

    def test_ceilings(self):
        hp = self.hp
        me = bpy.data.meshes.new("Innertak")
        me.from_pydata([(0, 0, 2.4), (1.95, 0, 2.4), (1.95, 3, 2.4), (0, 3, 2.4)], [], [(0, 3, 2, 1)])  # faces down
        o = bpy.data.objects.new("Innertak", me)
        c = bpy.data.collections.new("Innertak · Left")
        bpy.context.scene.collection.children.link(c)
        c.objects.link(o)
        hp.set_room_surface("ceiling", "MAT Blue", room="Left")
        self.assertEqual(face_materials(o), ["MAT Blue"])
        self.assertEqual(hp.room_surfaces("Left")["rooms"][0]["ceiling"]["from"], "room")

    def test_wallpaper(self):
        hp = self.hp
        path = os.path.join(tempfile.mkdtemp(), "pattern.png")
        img = bpy.data.images.new("pattern", 40, 80)
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        r = hp.create_wallpaper("Birds", path, repeat_width_cm=53)
        self.assertEqual(r["repeat_cm"], [53, 106.0])                    # height from the photo's shape
        m = bpy.data.materials["MAT Birds"]
        tex = next(n for n in m.node_tree.nodes if n.type == "TEX_IMAGE")
        self.assertEqual(tex.projection, "BOX")
        mp = next(n for n in m.node_tree.nodes if n.type == "MAPPING")
        self.assertAlmostEqual(mp.inputs["Scale"].default_value[0], 100 / 53, places=4)
        hp.set_room_surface("walls", "MAT Birds", room="Right")
        self.assertEqual(facing(self.mid, "+x"), {"MAT Birds"})

    def test_panel(self):
        self.hp.create_color("Green lino", hex="#5a8a5a", use=("floor",))
        bpy.ops.home_planner.room_material(room="Right", part="floor", material="MAT Green lino")
        self.assertEqual(bpy.data.objects["Floor · Right"].material_slots[0].material.name, "MAT Green lino")
        bpy.ops.home_planner.room_material(room="Right", part="floor", material="__clear__")
        self.assertEqual(self.hp.room_surfaces("Right")["rooms"][0]["floor"]["from"], "as built")
        bpy.ops.home_planner.pick_room(room="Right")
        self.assertEqual(bpy.context.scene["hp_ui_room"], "Right")

    def test_wallpaper_from_a_photo(self):
        hp = self.hp
        path = os.path.join(tempfile.mkdtemp(), "wallpaper photo.png")
        img = bpy.data.images.new("photo", 200, 160)
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        s = hp.straighten_photo(path, [(20, 140), (180, 140), (180, 20), (20, 20)], frame_cm=(53, 40))
        self.assertTrue(os.path.isfile(s["image"]))
        self.assertEqual(s["size_cm"], [53, 40])
        self.assertNotIn("_size", s)
        r = hp.create_wallpaper("Leaves", s["image"], repeat_width_cm=s["size_cm"][0],
                                repeat_height_cm=s["size_cm"][1])
        self.assertEqual(r["repeat_cm"], [53, 40])

    def test_wall_texture(self):
        hp = self.hp
        d = tempfile.mkdtemp()
        paths = []
        for name in ("nor.png", "rough.png"):
            img = bpy.data.images.new(name, 8, 8)
            img.filepath_raw = os.path.join(d, name)
            img.file_format = "PNG"
            img.save()
            paths.append(img.filepath_raw)
        m = hp.create_color("Plaster", hex="#d8d2c4")["material"]
        r = hp.add_wall_texture(m, paths[0], paths[1], strength=0.3, size_cm=150)
        self.assertTrue(r["roughness"])
        nt = bpy.data.materials[m].node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        self.assertTrue(bsdf.inputs["Normal"].is_linked)
        self.assertTrue(bsdf.inputs["Roughness"].is_linked)
        self.assertEqual(len([n for n in nt.nodes if n.name.startswith("HP wall")]), 6)
        hp.add_wall_texture(m, paths[0], strength=0.3)                      # again: replaced, no roughness
        self.assertEqual(len([n for n in nt.nodes if n.name.startswith("HP wall")]), 4)
        self.assertFalse(bsdf.inputs["Roughness"].is_linked)
        self.assertTrue(hp.add_wall_texture(m, paths[0], strength=0)["removed"])
        self.assertFalse(bsdf.inputs["Normal"].is_linked)
        with self.assertRaises(HPError):
            hp.add_wall_texture(m, os.path.join(d, "none.png"))
        self.assertTrue(hp.add_wall_texture(m)["roughness"])               # the bundled plaster
