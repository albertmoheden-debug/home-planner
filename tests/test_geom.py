# SPDX-License-Identifier: GPL-3.0-or-later
import unittest

from home_planner import geom


def sq(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


class GeomTest(unittest.TestCase):
    def test_overlap(self):
        self.assertGreater(geom.convex_overlap_depth(sq(0, 0, 2, 2), sq(1, 1, 3, 3)), 0.99)
        self.assertLessEqual(geom.convex_overlap_depth(sq(0, 0, 1, 1), sq(2, 0, 3, 1)), 0)
        self.assertAlmostEqual(geom.convex_overlap_depth(sq(0, 0, 1, 1), sq(1, 0, 2, 1)), 0)

    def test_gap(self):
        self.assertAlmostEqual(geom.convex_gap(sq(0, 0, 1, 1), sq(3, 0, 4, 1)), 2)
        self.assertAlmostEqual(geom.convex_gap(sq(0, 0, 1, 1), sq(0.5, 0.5, 4, 1)), 0)

    def test_closed_room_inside_faces(self):
        # 400 x 300 inside, walls drawn on the inside face going counter-clockwise:
        # the wall extends to the right of the direction of travel = outside.
        pts = [(0, 0), (400, 0), (400, 300), (0, 300)]
        rep = geom.segment_report(pts, True, 10, "left")
        self.assertAlmostEqual(rep[0]["left_face"], 400)
        self.assertAlmostEqual(rep[0]["right_face"], 420)
        self.assertAlmostEqual(rep[1]["left_face"], 300)
        self.assertAlmostEqual(rep[1]["right_face"], 320)

    def test_center_open(self):
        rep = geom.segment_report([(0, 0), (300, 0), (300, 200)], False, 10, "center")
        self.assertAlmostEqual(rep[0]["line"], 300)
        self.assertAlmostEqual(rep[0]["left_face"], 295)   # inner corner
        self.assertAlmostEqual(rep[0]["right_face"], 305)  # outer corner

    def test_openings(self):
        pieces = geom.wall_pieces([(0, 0), (500, 0)], False, 10, 240,
                                  openings=[{"segment": 0, "offset": 100, "width": 90, "height": 210, "sill": 0},
                                            {"segment": 0, "offset": 300, "width": 120, "height": 120, "sill": 90}])
        # left solid, door header, middle solid, window sill + header, right solid
        self.assertEqual(len(pieces), 6)
        with self.assertRaises(ValueError):
            geom.wall_pieces([(0, 0), (100, 0)], False, 10, 240,
                             openings=[{"segment": 0, "offset": 50, "width": 90, "height": 210}])

    def test_polygon(self):
        self.assertAlmostEqual(geom.polygon_area(sq(0, 0, 2, 3)), 6)
        self.assertEqual(geom.polygon_centroid(sq(0, 0, 2, 2)), (1, 1))
        self.assertTrue(geom.point_in_polygon((1, 1), sq(0, 0, 2, 2)))
        self.assertFalse(geom.point_in_polygon((3, 1), sq(0, 0, 2, 2)))
