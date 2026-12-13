# SPDX-License-Identifier: GPL-3.0-or-later
"""Pictures from photos: a synthetic photo of a 40 x 30 cm picture taken at an angle."""
import math
import os
import tempfile

import bpy
import numpy as np

from helpers import SceneTest
from home_planner import pictures as P

PIC_CM = (40.0, 30.0)
F_PX = 1600.0
IMG_W, IMG_H = 1600, 1200


def rot(ax, ay):
    cx, sx, cy, sy = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    return Ry @ Rx


R = rot(math.radians(12), math.radians(28))
T = np.array([0.03, -0.02, 1.1])        # metres, plane origin in camera space
K = np.array([[F_PX, 0, IMG_W / 2], [0, F_PX, IMG_H / 2], [0, 0, 1.0]])


def project(pts_cm):
    """Plane points (x right, y down, cm; picture top-left at 0,0) -> photo pixels."""
    out = []
    for x, y in pts_cm:
        c = R @ np.array([x / 100.0, y / 100.0, 0.0]) + T
        p = K @ c
        out.append([float(p[0] / p[2]), float(p[1] / p[2])])
    return out


def render_photo(path):
    """Ray-trace the wall plane: picture = horizontal colour bands, wall = grey, A4 = white."""
    ys, xs = np.mgrid[0:IMG_H, 0:IMG_W]
    rays = np.linalg.inv(K) @ np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5, np.ones(xs.size)])
    n = R[:, 2]
    t = (n @ T) / (n @ rays)
    pts = rays * t
    local = R.T @ (pts - T[:, None]) * 100.0            # cm on the plane
    u, v = local[0], local[1]
    img = np.full((xs.size, 4), 0.5, dtype=np.float32)
    img[:, 3] = 1
    a4 = (u >= 45) & (u <= 66) & (v >= 0) & (v <= 29.7)
    img[a4, :3] = 0.95
    inside = (u >= 0) & (u <= PIC_CM[0]) & (v >= 0) & (v <= PIC_CM[1])
    band = np.clip((v / PIC_CM[1] * 3).astype(int), 0, 2)
    cols = np.array([[0.9, 0.2, 0.1], [0.1, 0.6, 0.2], [0.1, 0.2, 0.9]], dtype=np.float32)
    img[inside, :3] = cols[band[inside]]
    img = img.reshape(IMG_H, IMG_W, 4)
    P._save_array(img, path)


class PictureTest(SceneTest):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.photo = os.path.join(cls.dir, "photo.png")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        render_photo(cls.photo)
        cls.frame_px = project([(0, 0), (PIC_CM[0], 0), PIC_CM, (0, PIC_CM[1])])

    def test_aspect_from_perspective(self):
        aspect, f = P.rect_aspect(self.frame_px, (IMG_W / 2, IMG_H / 2))
        self.assertAlmostEqual(aspect, 40 / 30, delta=0.005)
        self.assertAlmostEqual(f, F_PX, delta=20)

    def test_a4(self):
        a4 = project([(45, 0), (66, 0), (66, 29.7), (45, 29.7)])
        w, h = P.frame_size_from_a4(self.frame_px, a4)
        self.assertAlmostEqual(w, 40, delta=0.1)
        self.assertAlmostEqual(h, 30, delta=0.1)

    def test_ruler(self):
        ruler = project([(5, PIC_CM[1]), (35, PIC_CM[1])])   # 30 cm along the bottom edge
        w, h, _ = P.frame_size_from_ruler(self.frame_px, ruler, 30.0, (IMG_W / 2, IMG_H / 2))
        self.assertAlmostEqual(w, 40, delta=0.3)
        self.assertAlmostEqual(h, 30, delta=0.3)

    def test_picture_from_photo(self):
        a4 = project([(45, 0), (66, 0), (66, 29.7), (45, 29.7)])
        r = self.hp.picture_from_photo(self.photo, self.frame_px, "Bands", room="Living Room", a4_px=a4,
                                       location_cm=(100, 0, 150))
        self.assertEqual(r["method"], "A4 sheet")
        self.assertEqual(r["size_cm"], [40.0, 30.0])
        o = bpy.data.objects[r["object"]]
        self.assertEqual(o.name, "Picture Bands · Living Room")
        self.assertEqual(self.hp.size(o.name)["size_cm"][0], 40.0)
        self.assertEqual(self.hp.size(o.name)["size_cm"][2], 30.0)
        straight = P._load_array(r["straightened_image"])
        h, w = straight.shape[:2]
        self.assertAlmostEqual(w / h, 40 / 30, delta=0.02)
        # the three colour bands are straight after rectifying: check the middle of each band
        for k, ch in ((0, 0), (1, 1), (2, 2)):
            row = straight[int((k + 0.5) * h / 3)]
            self.assertGreater(float(np.median(row[:, ch])), 0.5, "band %d" % k)
