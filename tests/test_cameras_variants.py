# SPDX-License-Identifier: GPL-3.0-or-later
import math

import bpy

from helpers import SceneTest
from home_planner.util import HPError


class CameraTest(SceneTest):
    def test_room_camera(self):
        hp = self.hp
        hp.add_room("Kitchen", [[0, 0], [400, 0], [400, 300], [0, 300]])
        r = hp.create_room_camera("Kitchen")
        cam = bpy.data.objects["Camera · Kitchen"]
        self.assertAlmostEqual(cam.location.z, 1.6, places=3)
        self.assertTrue(0 < cam.location.x < 4 and 0 < cam.location.y < 3)
        # looks towards the room centre
        fwd = cam.matrix_world.to_quaternion() @ __import__("mathutils").Vector((0, 0, -1))
        to_c = __import__("mathutils").Vector((2, 1.5, 1.1)) - cam.location
        self.assertGreater(fwd.normalized().dot(to_c.normalized()), 0.99)
        self.assertEqual(bpy.context.scene.camera, cam)
        hp.create_plan_camera()
        self.assertEqual(bpy.data.objects["Camera · Plan"].data.type, "ORTHO")
        self.assertEqual(len(hp.cameras_list()), 2)
        self.assertIn("looking_through", hp.view_camera("Camera · Plan"))
        self.assertIn("views", hp.leave_camera())
        self.assertEqual(bpy.context.scene.camera.name, "Camera · Plan")
        with self.assertRaises(HPError):
            hp.create_room_camera("Nowhere")

    def test_l_shaped_room_camera_sees_both_arms(self):
        hp = self.hp
        hp.add_room("Living", [[0, 0], [600, 0], [600, 200], [200, 200], [200, 600], [0, 600]])
        hp.create_room_camera("Living")
        cam = bpy.data.objects["Camera · Living"]
        # the inner corner of the L sees both arms; the tip of one arm sees only that arm
        self.assertLess(cam.location.x, 1.0)
        self.assertLess(cam.location.y, 1.0)


class VariantTest(SceneTest):
    def test_selector(self):
        hp = self.hp
        r = hp.create_selector("Wardrobes", "Bedroom", ["Current", "Sliding doors", "Hinged doors"])
        sel = r["selector"]
        self.assertEqual(sel, "Selector · Wardrobes · Bedroom")
        a = hp.place_product("Old wardrobe", "Bedroom", (100, 58, 240))["object"]
        b = hp.place_product("PAX sliding", "Bedroom", (200, 66, 236))["object"]
        c = hp.place_product("PAX hinged", "Bedroom", (200, 60, 236))["object"]
        hp.add_to_option(sel, 0, [a])
        hp.add_to_option(sel, "Sliding doors", [b])
        hp.add_to_option(sel, 2, [c])
        bpy.context.view_layer.update()
        vis = lambda n: not bpy.data.objects[n].hide_viewport  # noqa: E731
        self.assertEqual((vis(a), vis(b), vis(c)), (True, False, False))
        hp.set_variant(sel, "hinged doors")
        self.assertEqual((vis(a), vis(b), vis(c)), (False, False, True))
        self.assertTrue(bpy.data.objects[b].hide_render)
        s = hp.selectors()[0]
        self.assertEqual(s["current_label"], "2 · Hinged doors")
        self.assertEqual(len(s["options"]), 3)
        with self.assertRaises(HPError):
            hp.set_variant(sel, "Glass doors")

    def test_existing_style_selector(self):
        """A selector like the ones in the Björnstigen file (property 'Layout', no hp_ tags)."""
        e = bpy.data.objects.new("Picture wall · dining table", None)
        bpy.context.scene.collection.objects.link(e)
        e["Layout"] = 0
        e.id_properties_ui("Layout").update(min=0, max=1, items=[("0", "0 · All", "", 0, 0),
                                                                 ("1", "1 · Nine", "", 0, 1)])
        self.assertEqual(self.hp.selectors()[0]["property"], "Layout")
        self.hp.set_variant("Picture wall", "Nine")
        self.assertEqual(e["Layout"], 1)


class SurfaceAndGroupTest(SceneTest):
    def test_surfaces(self):
        hp = self.hp
        a = hp.place_product("Cabinet A", "Kitchen", (60, 60, 80))["object"]
        b = hp.place_product("Cabinet B", "Kitchen", (60, 60, 80))["object"]
        hp.create_material("Oak", "#b48a5a")
        hp.create_material("White", "#f0efea")
        hp.create_surface("Fronts", "Kitchen", [a, b], ["MAT Oak", "MAT White"])
        self.assertEqual(bpy.data.objects[a].material_slots[0].material.name, "MAT Oak")
        hp.set_surface("Fronts · Kitchen", "MAT White")
        self.assertEqual(bpy.data.objects[b].material_slots[0].material.name, "MAT White")
        self.assertEqual(hp.surfaces_list()[0]["current"], "MAT White")
        with self.assertRaises(HPError):
            hp.set_surface("Fronts · Kitchen", "MAT Pink")

    def test_groups(self):
        hp = self.hp
        hp.place_product("Sofa", "Living Room", (200, 90, 80))
        hp.place_product("Chair", "Kitchen", (45, 50, 80))
        g = hp.groups_list()
        self.assertEqual(sorted(r["room"] for r in g["rooms"]), ["Kitchen", "Living Room"])
        hp.show("Furniture", False)
        self.assertFalse(bpy.data.objects["Sofa · Living Room"].visible_get())
        self.assertFalse(bpy.data.objects["Chair · Kitchen"].visible_get())
        hp.show("Kitchen", True)
        hp.show("Furniture · Kitchen", True)
        self.assertTrue(bpy.data.objects["Chair · Kitchen"].visible_get())
        self.assertEqual(hp.check_names()["problems"], [])

    def test_help_and_describe(self):
        txt = self.hp.help()
        self.assertIn("place_product", txt)
        self.assertIn("size_cm", self.hp.help("place_product"))
        self.assertIn("frame_px", self.hp.help("picture_from_photo"))
        d = self.hp.describe()
        self.assertTrue(d["ok"])
