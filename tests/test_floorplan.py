# SPDX-License-Identifier: GPL-3.0-or-later
"""Floor plan step on a generated plan image with known walls (no private files)."""
import os
import tempfile

import bpy
import numpy as np

from helpers import SceneTest

W, H = 600, 400
# outer walls 12 px thick: x 50..62 and 538..550, y 40..52 and 348..360; inner wall x 300..306
# one door gap in the inner wall (y 150..200). Scale: 1 px = 2 cm.


def make_plan(path):
    img = np.ones((H, W, 4), dtype=np.float32)
    img[40:52, 50:550, :3] = 0
    img[348:360, 50:550, :3] = 0
    img[40:360, 50:62, :3] = 0
    img[40:360, 538:550, :3] = 0
    img[52:150, 300:306, :3] = 0
    img[200:348, 300:306, :3] = 0
    img[120:123, 100:250, :3] = 0.2     # a thin furniture line: must be ignored (too thin)
    im = bpy.data.images.new("plan", W, H, alpha=True)
    im.pixels.foreach_set(img[::-1].ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


class FloorplanTest(SceneTest):
    def test_plan_to_walls(self):
        hp = self.hp
        path = os.path.join(tempfile.mkdtemp(), "plan.png")
        make_plan(path)
        r = hp.add_floorplan(path)
        self.assertEqual(r["size_px"], [W, H])
        lines = hp.find_wall_lines()
        v = [(l["from_px"], l["to_px"], tuple(l["span_px"])) for l in lines["vertical"]]
        self.assertIn((50, 62, (40, 360)), v)
        self.assertIn((538, 550, (40, 360)), v)
        self.assertIn((300, 306, (40, 150)), v)       # inner wall (runs into the outer wall), split by the door
        self.assertIn((300, 306, (200, 360)), v)
        self.assertEqual(len(v), 4)
        h = [(l["from_px"], l["to_px"]) for l in lines["horizontal"]]
        self.assertEqual(sorted(h), [(40, 52), (348, 360)])
        # calibrate: inside width 62..538 = 476 px is 952 cm
        c = hp.calibrate_floorplan([62, 200], [538, 200], 952, origin_px=[50, 40])
        self.assertAlmostEqual(c["cm_per_px"], 2.0)
        self.assertEqual(hp.px_to_cm([[62, 52]]), [[24.0, -24.0]])
        self.assertEqual(hp.cm_to_px([[24.0, -24.0]]), [[62.0, 52.0]])
        pts = hp.px_to_cm([[56, 46], [544, 46], [544, 354], [56, 354]])
        w = hp.draw_walls(pts, thickness_cm=24, closed=True, name="Outer walls")
        self.assertEqual([s["right_face"] for s in w["segments"]][:2], [952.0, 592.0])  # inside faces
        plan = bpy.data.objects["Floor Plan"]
        self.assertAlmostEqual(plan.empty_display_size, 12.0)       # 600 px * 2 cm
        self.assertAlmostEqual(plan.location.x, -1.0)
        self.assertAlmostEqual(plan.location.y, 0.8)
        self.assertTrue(plan.hide_render)

    def test_scale_check_and_flags(self):
        hp = self.hp
        path = os.path.join(tempfile.mkdtemp(), "plan.png")
        make_plan(path)
        hp.add_floorplan(path)
        lines = hp.find_wall_lines()
        self.assertIsNone(lines["vertical"][0]["thickness_cm"])          # pixels are not cm yet
        self.assertIn("thickness_cm is empty", lines["note"])
        # three printed dimensions: two agree (2 cm/px), the 'overall' one is 3 % off
        r = hp.check_scale([[[62, 200], [538, 200], 952], [[62, 100], [300, 100], 476],
                            [[50, 380], [550, 380], 970]])
        self.assertEqual(r["disagree"], 1)
        self.assertFalse(r["dimensions"][2]["agrees"])
        self.assertAlmostEqual(r["median_cm_per_px"], 2.0)
        hp.calibrate_floorplan([62, 200], [538, 200], 952, origin_px=[50, 40])
        lines = hp.find_wall_lines()
        self.assertEqual(lines["vertical"][0]["thickness_cm"], 24.0)
        self.assertNotIn("flag", lines["vertical"][0])

    def test_check_against_plan(self):
        hp = self.hp
        path = os.path.join(tempfile.mkdtemp(), "plan.png")
        make_plan(path)
        hp.add_floorplan(path)
        hp.calibrate_floorplan([62, 200], [538, 200], 952, origin_px=[50, 40])
        hp.draw_walls(hp.px_to_cm([[56, 46], [544, 46], [544, 354], [56, 354]]), thickness_cm=24, closed=True,
                      name="Outer walls")
        n = len(bpy.data.objects)
        out = os.path.join(tempfile.mkdtemp(), "check.png")
        r = hp.check_against_plan(out, resolution_px=300)
        self.assertTrue(os.path.isfile(r["image"]))
        self.assertEqual(len(bpy.data.objects), n + 1)                  # only the plan camera is new
        self.assertNotIn("hp plan check", bpy.data.materials)
