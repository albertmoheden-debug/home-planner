# SPDX-License-Identifier: GPL-3.0-or-later
import unittest

from home_planner import naming as N


class NamingTest(unittest.TestCase):
    def test_item(self):
        self.assertEqual(N.item_name("Sofa", "Living Room"), "Sofa · Living Room")
        self.assertEqual(N.parse_item("Sofa · Living Room"), ("Sofa", "Living Room"))
        self.assertEqual(N.parse_item("Sofa · Living Room · 2"), ("Sofa", "Living Room"))
        self.assertEqual(N.parse_item("KIVIK · 3-seat · Living Room"), ("KIVIK · 3-seat", "Living Room"))
        self.assertEqual(N.parse_item("Sofa"), ("Sofa", None))
        self.assertEqual(N.parse_item("Sofa · Living Room.001"), ("Sofa", "Living Room"))

    def test_unique(self):
        self.assertEqual(N.unique("Chair · Kitchen", set()), "Chair · Kitchen")
        self.assertEqual(N.unique("Chair · Kitchen", {"Chair · Kitchen"}), "Chair · Kitchen · 2")
        self.assertEqual(N.unique("Chair · Kitchen", {"Chair · Kitchen", "Chair · Kitchen · 2"}),
                         "Chair · Kitchen · 3")

    def test_collections(self):
        self.assertEqual(N.room_collection("Kitchen"), "Room · Kitchen")
        self.assertEqual(N.group_collection("Furniture", "Kitchen"), "Furniture · Kitchen")
        self.assertEqual(N.selector_name("Wardrobes", "Bedroom"), "Selector · Wardrobes · Bedroom")
        self.assertEqual(N.option_collection(1, "Sliding doors"), "1 · Sliding doors")
        self.assertEqual(N.parse_option_collection("1 · Sliding doors"), (1, "Sliding doors"))
        self.assertEqual(N.surface_name("Fronts", "Kitchen"), "Fronts · Kitchen")
        self.assertEqual(N.material_name("Oak"), "MAT Oak")
        self.assertEqual(N.material_name("MAT Oak"), "MAT Oak")

    def test_check(self):
        self.assertEqual(N.check_name("Sofa · Living Room"), [])
        self.assertTrue(N.check_name("Sofa·Living Room"))
        self.assertTrue(N.check_name("Sofa  · Living Room"))
        self.assertTrue(N.check_name(" Sofa"))
