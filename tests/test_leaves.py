# SPDX-License-Identifier: GPL-3.0-or-later
"""Hand-built door leaves: open on a hinge or slide, the knob goes along, closed is exactly closed."""
import bpy
from mathutils import Vector

from helpers import SceneTest
from home_planner import leaves, ops
from home_planner.util import HPError


def box(name, sx, sy, sz, at=(0, 0, 0)):
    """A box with its origin at a corner, like a leaf someone modelled."""
    v = [(x, y, z) for x in (0, sx) for y in (0, sy) for z in (0, sz)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = at
    bpy.context.view_layer.update()
    return o


class LeafTest(SceneTest):
    def setUp(self):
        super().setUp()
        self.leaf = box("Wardrobe door", 0.8, 0.02, 2.0, at=(1, 2, 0))
        self.knob = box("Wardrobe door · knob", 0.02, 0.03, 0.03, at=(1.7, 1.97, 1.0))

    def world(self, o, local):
        bpy.context.view_layer.update()
        return o.matrix_world @ Vector(local)

    def test_what_looks_like_a_leaf(self):
        self.assertTrue(leaves.looks_like_leaf(self.leaf))
        self.assertFalse(leaves.looks_like_leaf(box("Wall", 4.0, 0.1, 2.5)))
        self.assertFalse(leaves.looks_like_leaf(self.knob))
        with self.assertRaises(HPError):
            self.hp.open_leaf("Wall", 1)

    def test_the_knob_tells_the_hinge_and_the_way(self):
        c = leaves._config(self.leaf)                    # knob near the right edge, on the -y face
        self.assertEqual((c["kind"], c["hinge"], c["swing"]), ("hinge", "left", -1))
        self.knob.location = (1.05, 2.02, 1.0)           # near the left edge, on the +y face
        c = leaves._config(self.leaf)
        self.assertEqual((c["hinge"], c["swing"]), ("right", 1))

    def test_hinge_opens_and_closes_exactly(self):
        hp = self.hp
        start = self.leaf.matrix_world.copy()
        knob = self.knob.matrix_world.translation.copy()
        r = hp.open_leaf("Wardrobe door", 1, kind="hinge", hinge="left", swing=-1, max_deg=90)
        self.assertEqual((r["kind"], r["hinge"], r["open"]), ("hinge", "left", 1.0))
        self.assertEqual(r["goes_along"], ["Wardrobe door · knob"])
        hinge = self.world(self.leaf, (0, 0, 0))
        self.assertLess((hinge - Vector((1, 2, 0))).length, 1e-4)        # the hinge edge stays
        free = self.world(self.leaf, (0.8, 0, 0))
        self.assertAlmostEqual(free.x, 1.0, places=4)                      # 90°: straight out …
        self.assertAlmostEqual(free.y, 2.0 - 0.8, places=4)                # … towards -y
        self.assertGreater((self.knob.matrix_world.translation - knob).length, 0.5)
        hp.open_leaf("Wardrobe door", 0)
        bpy.context.view_layer.update()
        for a, b in zip(start, self.leaf.matrix_world):
            for x, y in zip(a, b):
                self.assertAlmostEqual(x, y, places=5)
        self.assertLess((self.knob.matrix_world.translation - knob).length, 1e-5)
        self.assertNotIn("rest", leaves._config(self.leaf))               # closed: free to move again

    def test_other_side_and_other_way(self):
        hp = self.hp
        hp.open_leaf("Wardrobe door", 1, hinge="right", swing=1, max_deg=90)
        free = self.world(self.leaf, (0, 0, 0))                            # the left edge is free now
        self.assertAlmostEqual(free.x, 1.78, places=4)                      # turned about the far face
        self.assertGreater(free.y, 2.5)                                    # towards +y

    def test_slide(self):
        hp = self.hp
        r = hp.open_leaf("Wardrobe door", 0.5, kind="slide", hinge="left")
        self.assertEqual(r["kind"], "slide")
        self.assertAlmostEqual(self.world(self.leaf, (0, 0, 0)).x, 1 - 0.4, places=4)
        self.assertAlmostEqual(self.knob.matrix_world.translation.x, 1.7 - 0.4, places=4)

    def test_slider_and_sliding_name(self):
        sliding = box("A · sliding door 100 · front", 1.0, 0.02, 2.2)
        self.assertEqual(leaves._config(sliding)["kind"], "slide")
        self.leaf.hp_leaf_open = 1.0                                       # the panel's slider
        self.assertGreater(abs(self.leaf.rotation_euler.z), 1.0)
        self.leaf.hp_leaf_open = 0.0
        self.assertAlmostEqual(self.leaf.rotation_euler.z, 0.0, places=5)


class RenderExposureTest(SceneTest):
    def test_render_brightness_is_for_the_render_only(self):
        sc = bpy.context.scene
        sc.view_settings.exposure = -0.7
        ops._render_exposure(sc, 1.25)
        self.assertAlmostEqual(sc.view_settings.exposure, 1.25)
        ops._render_done()
        self.assertAlmostEqual(sc.view_settings.exposure, -0.7, places=5)
        self.assertNotIn(ops._render_done, bpy.app.handlers.render_complete)


class SmallLeafTest(SceneTest):
    def test_named_like_a_door_or_asked_for(self):
        self.assertTrue(leaves.looks_like_leaf(box("Cupboard front", 0.4, 0.02, 0.7)))
        self.assertFalse(leaves.looks_like_leaf(box("Side panel", 0.6, 0.02, 2.3)))
        self.assertFalse(leaves.looks_like_leaf(box("Door casing", 0.2, 0.02, 2.1)))
        panel = box("Panel", 0.4, 0.02, 0.7)
        self.assertFalse(leaves.looks_like_leaf(panel))                    # a picture is that size too
        self.hp.open_leaf("Panel", 0.5)
        self.assertTrue(leaves.looks_like_leaf(panel))                     # now the panel shows it
