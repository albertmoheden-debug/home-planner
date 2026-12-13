# SPDX-License-Identifier: GPL-3.0-or-later
import os
import unittest

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIXTURES = os.path.join(HERE, "fixtures")


def empty_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


class SceneTest(unittest.TestCase):
    """Each test starts from an empty factory scene."""

    def setUp(self):
        empty_scene()
        import home_planner.api as hp
        self.hp = hp

    def assertNear(self, a, b, tol=0.15, msg=None):
        self.assertLessEqual(abs(a - b), tol, msg or "%r != %r (tol %r)" % (a, b, tol))
