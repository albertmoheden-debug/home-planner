# SPDX-License-Identifier: GPL-3.0-or-later
"""adopt_house on a hand-built house with Swedish names (like a real file made before Home Planner)."""
import bpy

from helpers import SceneTest


def coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent.children if parent else bpy.context.scene.collection.children).link(c)
    return c


def box(name, c, x0, x1, y0, y1, z0, z1, parent=None):
    me = bpy.data.meshes.new(name)
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    me.from_pydata(v, [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
    o = bpy.data.objects.new(name, me)
    c.objects.link(o)
    if parent:
        o.parent = parent
    return o


def build_hand_made_house():
    hus = coll("Hus")
    vaggar = coll("Väggar", hus)
    # one wall along y = 0 with a 90 cm door from x = 1.5 to 2.4 (built as three boxes in one object)
    me = bpy.data.meshes.new("Vägg söder")
    verts, faces = [], []
    for (x0, x1, z0, z1) in ((0, 1.5, 0, 2.4), (2.4, 4.0, 0, 2.4), (1.5, 2.4, 2.1, 2.4)):
        b = len(verts)
        verts += [(x, y, z) for z in (z0, z1) for y in (-0.12, 0) for x in (x0, x1)]
        faces += [(b + i, b + j, b + k, b + l) for i, j, k, l in
                  ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))]
    me.from_pydata(verts, [], faces)
    vaggar.objects.link(bpy.data.objects.new("Vägg söder", me))
    box("Vägg väster", vaggar, -0.12, 0, -0.12, 3.0, 0, 2.4)
    rum = coll("Rum")
    kok = coll("Kök", rum)
    golv = bpy.data.meshes.new("Golv · Kök")
    golv.from_pydata([(0, 0, 0), (4, 0, 0), (4, 3, 0), (0, 3, 0)], [], [(0, 1, 2, 3)])
    kok.objects.link(bpy.data.objects.new("Golv · Kök", golv))
    mobler = coll("Möbler · Kök", kok)
    box("Bänk", mobler, 2.5, 3.5, 0.3, 0.9, 0, 0.9)
    box("Matta", mobler, 0.2, 2.2, 1.2, 2.8, 0, 0.01)      # a rug: things may stand on it
    grp = bpy.data.objects.new("Fåtölj med pall", None)
    mobler.objects.link(grp)
    grp.location = (1.0, 2.0, 0)
    box("Fåtölj", mobler, -0.4, 0.4, -0.4, 0.4, 0, 0.8, parent=grp)
    box("Pall", mobler, -0.25, 0.25, 0.5, 0.9, 0, 0.4, parent=grp)
    ljud = coll("Högtalare · ljud", mobler)          # a sub-collection whose name is not a room
    box("Högtalare", ljud, 3.6, 3.8, 2.6, 2.8, 0, 0.3)
    bpy.context.view_layer.update()


class AdoptTest(SceneTest):
    def test_adopt_hand_made_house(self):
        hp = self.hp
        build_hand_made_house()
        dry = hp.adopt_house(floors=["Golv · Kök"], walls=["Väggar"], furniture=["Möbler · Kök"])
        self.assertTrue(dry["dry_run"])
        self.assertEqual(dry["rooms"], [{"room": "Kök", "floor": "Golv · Kök"}])
        self.assertEqual(dry["walls"], 2)
        self.assertEqual(sorted(f["object"] for f in dry["furniture"]), ["Bänk", "Fåtölj med pall", "Högtalare", "Matta"])
        self.assertEqual({f["room"] for f in dry["furniture"]}, {"Kök"})   # "ljud" is not a room
        self.assertNotIn("hp_movable", bpy.data.objects["Bänk"])          # dry run changed nothing

        r = hp.adopt_house(floors=["Golv · Kök"], walls=["Väggar"], furniture=["Möbler · Kök"], apply=True)
        self.assertFalse(r["dry_run"])
        self.assertEqual(bpy.data.objects["Bänk"].name, "Bänk")             # never renamed
        self.assertEqual(hp.rooms()[0]["room"], "Kök")
        self.assertEqual([g["room"] for g in hp.groups_list()["rooms"]], ["Kök"])
        hp.create_room_camera("Kök")
        self.assertEqual(hp.collisions(), [])

        # 'Bänk' was built with its origin at the world origin: adopt_house flags it
        flags = {f["object"]: f.get("flag") for f in dry["furniture"]}
        self.assertIn("origin", flags["Bänk"] or "")
        self.assertIsNone(flags["Fåtölj med pall"])
        # into the real wall (bench spans y 30-90 cm, wall y -12-0): refused
        r = hp.move_furniture("Bänk", dy_cm=-35)
        self.assertFalse(r["moved"])
        self.assertEqual(r["collisions"][0]["with"], "Vägg söder")
        # out through the door hole (x 150-240): the 100 cm bench hits the door frame
        r = hp.move_furniture("Bänk", dx_cm=-105, dy_cm=-60)
        self.assertFalse(r["moved"])
        # the armchair group moves as one piece and collides as one piece
        r = hp.move_furniture("Fåtölj med pall", x_cm=300, y_cm=200)
        self.assertTrue(r["moved"], r)
        self.assertAlmostEqual(bpy.data.objects["Pall"].matrix_world.translation.x, 3.0, places=4)
        r = hp.move_furniture("Fåtölj med pall", x_cm=10, y_cm=200)    # 40 cm wide: into the west wall
        self.assertFalse(r["moved"])
        self.assertEqual(r["collisions"][0]["with"], "Vägg väster")

        # undo
        hp.remove_adoption()
        self.assertNotIn("hp_movable", bpy.data.objects["Bänk"])
        self.assertEqual(tuple(bpy.data.objects["Bänk"].lock_location), (False, False, False))
        self.assertEqual(hp.rooms(), [])

    def test_skirting_stops_at_hand_built_door(self):
        hp = self.hp
        build_hand_made_house()
        hp.adopt_house(floors=["Golv · Kök"], walls=["Väggar"], furniture=["Möbler · Kök"], apply=True)
        hp.add_skirting(room="Kök")
        o = next(x for x in bpy.data.objects if x.get("hp_kind") == "trim")
        pts = [o.matrix_world @ v.co for v in o.data.vertices]
        south = [p for p in pts if abs(p.y) < 0.05]
        # the run along the south wall ends at the door's two sides
        self.assertTrue([p for p in south if abs(p.x - 1.5) < 0.04], [round(p.x, 2) for p in south])
        self.assertTrue([p for p in south if abs(p.x - 2.4) < 0.04], [round(p.x, 2) for p in south])
        self.assertFalse([p for p in south if 1.56 < p.x < 2.34])
        self.assertTrue([p for p in pts if abs(p.x) < 0.05 and p.y > 2.5])  # along the west wall


class ChosenTest(SceneTest):
    def test_target_and_focus(self):
        from home_planner import focus
        hp = self.hp
        build_hand_made_house()
        tak = coll("Innertak · Kök")
        box("Innertaket", tak, 0, 4, 0, 3, 2.4, 2.45)
        hp.adopt_house(floors=["Golv · Kök"], walls=["Väggar"], furniture=["Möbler · Kök"], apply=True)
        golv = bpy.data.objects["Golv · Kök"]
        stool = bpy.data.objects["Pall"]
        kok = bpy.data.collections["Kök"]
        self.assertEqual(focus.target(None, False, None)["kind"], "house")
        self.assertEqual(focus.target(golv, True, None), {"kind": "room", "name": "Kök"})
        self.assertEqual(focus.target(golv, False, kok), {"kind": "room", "name": "Kök"})   # the Outliner
        self.assertEqual(focus.target(None, False, bpy.data.collections["Möbler · Kök"])["name"], "Kök")
        t = focus.target(stool, True, None)
        self.assertEqual((t["kind"], t["name"]), ("furniture", "Fåtölj med pall"))
        r = hp.focus_on("furniture", "Fåtölj med pall")
        self.assertIn("Innertak · Kök", r["hidden"])           # ceilings out of the way
        lcs = {lc.collection.name: lc for lc in __import__("home_planner").groups._layer_collections()}
        self.assertTrue(lcs["Innertak · Kök"].hide_viewport)
        self.assertFalse(lcs["Kök"].hide_viewport)               # its own room stays
        self.assertTrue(hp.unfocus()["unfocused"])
        self.assertFalse(lcs["Innertak · Kök"].hide_viewport)
        self.assertFalse(hp.unfocus()["unfocused"])
        self.assertTrue(hp.simple_outliner(True)["simple"])      # no Outliner in a background run: still fine
        self.assertFalse(hp.simple_outliner(False)["simple"])
