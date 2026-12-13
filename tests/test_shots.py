# SPDX-License-Identifier: GPL-3.0-or-later
"""Pictures to order: a level camera framed on what should show, and renders of every option."""
import math
import os
import tempfile

import bpy
from mathutils import Vector

from helpers import SceneTest
from home_planner.util import HPError


def box(name, loc, size):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    return o.name


class ShotsTest(SceneTest):
    def wall_options(self):
        """A selector with a small and a wide 'picture wall' on the wall at y = 5 m."""
        hp = self.hp
        sel = hp.create_selector("Pictures", "Dining", ["Small", "Wide"])["selector"]
        hp.add_to_option(sel, 0, [box("Small", (2, 5, 1.6), (0.6, 0.05, 0.4))])
        hp.add_to_option(sel, 1, [box("Wide", (2, 5, 1.6), (3.0, 0.05, 0.8))])
        bpy.context.view_layer.update()
        return sel

    def test_camera_level_and_framed(self):
        hp = self.hp
        sel = self.wall_options()
        r = hp.create_view_camera("Wall", look_at=[sel], stand_cm=(200, 100), eye_cm=125)
        cam = bpy.data.objects[r["object"]]
        self.assertEqual(r["object"], "Camera · Wall")
        # level: no tilt, so vertical lines stay vertical; it looks along +y towards the wall
        self.assertAlmostEqual(cam.rotation_euler.x, math.radians(90), places=4)
        self.assertAlmostEqual(cam.rotation_euler.y, 0.0, places=4)
        self.assertNear(r["heading_deg"], 90.0, 0.5)
        self.assertNear(cam.location.z, 1.25, 0.001)
        self.assertEqual(cam.data.sensor_fit, "VERTICAL")       # 4:5 portrait
        # the wide option decides the lens; only the small one gives a longer lens
        small = hp.create_view_camera("Wall", look_at=[sel], stand_cm=(200, 100), options=["Small"])
        self.assertGreater(small["lens_mm"], r["lens_mm"])
        # a wide wall in a portrait frame: the spare height goes below (table), not to the ceiling
        even = hp.create_view_camera("Even", look_at=[sel], stand_cm=(200, 100), eye_cm=125, room="even")
        self.assertGreater(even["shift_y"], 0)                   # the wall is above eye height
        self.assertGreater(even["shift_y"], r["shift_y"])
        with self.assertRaises(HPError):
            hp.create_view_camera("Even", look_at=[sel], stand_cm=(200, 100), room="up")
        # the selector is back on the option it had
        self.assertEqual(hp.selectors()[0]["current"], 0)
        with self.assertRaises(HPError):
            hp.create_view_camera("Wall", look_at=["Nothing here"], stand_cm=(200, 100))
        with self.assertRaises(HPError):
            hp.create_view_camera("Wall", look_at=[sel], stand_cm=(200, 490))  # too close to aim

    def test_render_every_option(self):
        hp = self.hp
        sel = self.wall_options()
        cam = hp.create_view_camera("Wall", look_at=[sel], stand_cm=(200, 100))["object"]
        sc = bpy.context.scene
        before = (sc.render.resolution_x, sc.render.engine, sc.world, len(bpy.data.lights))
        out = tempfile.mkdtemp()
        r = hp.render_views(cam, out, selector=sel, size_px=(40, 50), look="evening", samples=4)
        names = sorted(os.listdir(out))
        self.assertEqual(names, ["00 Small.jpg", "01 Wide.jpg", "overview.jpg"])
        self.assertEqual(len(r["files"]), 2)
        self.assertIn("exposure_measured", r)
        # the file's settings, lights and choice are put back
        self.assertEqual((sc.render.resolution_x, sc.render.engine, sc.world, len(bpy.data.lights)), before)
        self.assertEqual(hp.selectors()[0]["current"], 0)
        # one option by label, a fixed exposure, no overview for a single picture
        out2 = tempfile.mkdtemp()
        r = hp.render_views(cam, out2, selector=sel, options=["wide"], size_px=(40, 50), samples=4, exposure=0.5)
        self.assertEqual(os.listdir(out2), ["01 Wide.jpg"])
        self.assertEqual(r["exposure_ev"], 0.5)
        with self.assertRaises(HPError):
            hp.render_views(cam, out2, look="noon")
        with self.assertRaises(HPError):
            hp.render_views(cam, out2, selector=sel, options=["Huge"])

    def test_contact_sheet(self):
        out = tempfile.mkdtemp()
        files = []
        for k, c in enumerate(((1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1))):
            img = bpy.data.images.new("t%d" % k, 20, 25)
            img.pixels.foreach_set(list(c) * (20 * 25))
            img.filepath_raw = os.path.join(out, "%d.png" % k)
            img.file_format = "PNG"
            img.save()
            files.append(img.filepath_raw)
        path = self.hp.contact_sheet(files, os.path.join(out, "sheet.jpg"), width_px=300, gap_px=10)
        img = bpy.data.images.load(path)
        self.assertEqual(img.size[0], 300 - (300 - 40) % 3)
        bpy.data.images.remove(img)


class ViewCheckTest(SceneTest):
    def test_blocker_found_and_hidden(self):
        hp = self.hp
        wall = box("Wall", (2, 5, 1.2), (4, 0.1, 2.4))
        sofa = box("Sofa", (2, 2.5, 0.9), (2.5, 0.9, 1.8))
        cushion = box("Cushion", (2, 2.5, 1.9), (0.5, 0.3, 0.2))
        bpy.data.objects[cushion].parent = bpy.data.objects[sofa]
        cam = hp.create_view_camera("Wall", look_at=[wall], stand_cm=(200, 50), eye_cm=125, lens_mm=18)["object"]
        r = hp.check_view(cam, [wall], points=200)
        self.assertEqual(r["blockers"][0]["object"], "Sofa")
        self.assertIn("Sofa", r["hide_suggestion"])
        self.assertLess(r["visible"], 0.9)
        r2 = hp.check_view(cam, [wall], hide=["Sofa"], points=200)
        self.assertEqual(r2["blockers"], [])
        # hidden for the render only: back afterwards
        out = tempfile.mkdtemp()
        hp.render_views(cam, out, size_px=(20, 25), samples=2, exposure=0, hide=["Sofa"])
        self.assertFalse(bpy.data.objects[sofa].hide_render)
        self.assertFalse(bpy.data.objects[cushion].hide_render)
        with self.assertRaises(HPError):
            hp.check_view(cam, [wall], hide=["Nothing"])

    def test_hidden_shade_keeps_its_light(self):
        hp = self.hp
        wall = box("Wall", (2, 5, 1.2), (4, 0.1, 2.4))
        shade = box("Shade", (2, 3, 2.2), (0.5, 0.5, 0.3))
        lamp = bpy.data.objects.new("Bulb", bpy.data.lights.new("Bulb", "POINT"))
        bpy.context.scene.collection.objects.link(lamp)
        lamp.parent = bpy.data.objects[shade]
        from home_planner import shots
        undo = shots._hide_for_render(["Shade"])
        self.assertTrue(bpy.data.objects[shade].hide_render)
        self.assertFalse(lamp.hide_render)                  # the light under the shade stays on
        shots._unhide(undo)
        self.assertFalse(bpy.data.objects[shade].hide_render)
        self.assertEqual(hp.check_view(hp.create_view_camera("Wall", look_at=[wall], stand_cm=(200, 50))["object"],
                                       [wall], hide=["Shade"], points=50)["blockers"], [])


class HdriTest(SceneTest):
    def sky(self):
        """A tiny sky image with its sun at azimuth 90 (u = 0.25) and elevation 45 (v = 0.75)."""
        w, h = 64, 32
        img = bpy.data.images.new("sky", w, h, float_buffer=True)
        px = [0.2, 0.3, 0.5, 1.0] * (w * h)
        i = (24 * w + 16) * 4
        px[i:i + 3] = [500.0, 480.0, 450.0]
        img.pixels.foreach_set(px)
        path = os.path.join(tempfile.mkdtemp(), "sky.hdr")
        img.filepath_raw = path
        img.file_format = "HDR"
        img.save()
        bpy.data.images.remove(img)
        return path

    def test_sun_found_and_sky_turned(self):
        hp = self.hp
        path = self.sky()
        r = hp.hdri_sun(path)
        self.assertNear(r["azimuth_deg"], 90.0, 6.0)
        self.assertNear(r["elevation_deg"], 45.0, 6.0)
        wall = box("Wall", (2, 5, 1.2), (4, 0.1, 2.4))
        cam = hp.create_view_camera("Wall", look_at=[wall], stand_cm=(200, 50), eye_cm=125)["object"]
        sc = bpy.context.scene
        before = (sc.world, len(bpy.data.objects))
        out = tempfile.mkdtemp()
        hp.render_views(cam, out, size_px=(20, 25), samples=2, exposure=0, look="hdri", hdri=path,
                        sun_azimuth_deg=-30, sun_energy=3)
        self.assertEqual(len([f for f in os.listdir(out) if f.endswith(".jpg")]), 1)
        self.assertEqual((sc.world, len(bpy.data.objects)), before)       # world and sun lamp put back
        w = bpy.data.worlds["HP Sky"]
        mp = next(n for n in w.node_tree.nodes if n.type == "MAPPING")
        self.assertNear(math.degrees(mp.inputs["Rotation"].default_value[2]), r["azimuth_deg"] + 30, 0.01)
        with self.assertRaises(HPError):
            hp.render_views(cam, out, look="hdri")
        with self.assertRaises(HPError):
            hp.hdri_sun(os.path.join(out, "none.hdr"))

    def test_sky_stays_and_goes_back(self):
        hp = self.hp
        sc = bpy.context.scene
        own = bpy.data.objects.new("Own sun", bpy.data.lights.new("Own sun", "SUN"))
        sc.collection.objects.link(own)
        before = sc.world
        names = [s["name"] for s in hp.skies()["skies"]]
        self.assertIn("Day, light clouds", names)
        self.assertIn("Sunset", names)
        path = self.sky()
        r = hp.set_sky(path, sun_from_deg=-30, sun_height_deg=20)
        self.assertEqual(r["sun_from_deg"], -30.0)
        self.assertEqual(sc.world.name, "Sky")
        self.assertTrue(own.hide_render)
        sun = bpy.data.objects["Sun · Sky"]
        self.assertNear(math.degrees(math.asin(-(sun.rotation_euler.to_matrix() @ Vector((0, 0, -1))).z)), 20.0, 0.5)
        hp.set_sky(path, sun_from_deg=45)                  # the slider: height kept
        self.assertEqual(hp.sky_info()["sky"]["sun_height"], 20.0)
        self.assertTrue(hp.clear_sky()["cleared"])
        self.assertIs(sc.world, before)
        self.assertFalse(own.hide_render)
        self.assertIsNone(bpy.data.objects.get("Sun · Sky"))
        self.assertIsNone(hp.sky_info()["sky"])
        with self.assertRaises(HPError):
            hp.set_sky("No such sky")
