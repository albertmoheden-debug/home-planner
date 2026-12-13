# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the made-up example house with Home Planner's own commands.

    blender -b --factory-startup --python examples/build_example_house.py -- [examples/example_house.blend]

A small single-storey house, 9.6 x 7.2 m outside: living room with kitchen, bedroom,
bathroom and hall. Everything is invented. The furniture is size boxes and two simple
generated models (no maker's models, so the file can be shared).
"""

import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def _hp():
    try:
        import bl_ext.user_default.home_planner.api as hp  # installed extension
        return hp
    except ImportError:
        sys.path.insert(0, os.path.join(ROOT, "addon"))
        import home_planner
        try:
            home_planner.register()
        except ValueError:
            pass  # already registered
        import home_planner.api as hp
        return hp


def _make_models(folder):
    """Two simple multi-part 'products' exported as glTF, to show model import and merging."""
    import bpy

    def box(name, x0, x1, y0, y1, z0, z1, col):
        me = bpy.data.meshes.new(name)
        v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        me.from_pydata(v, [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
        m = bpy.data.materials.new(name)
        m.diffuse_color = (*col, 1)
        me.materials.append(m)
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        return o

    out = {}
    # chair 45 x 52 x 82 cm: seat, back, four legs
    bpy.ops.wm.read_factory_settings(use_empty=True)
    wood = (0.55, 0.38, 0.22)
    box("seat", -0.225, 0.225, -0.26, 0.26, 0.42, 0.46, wood)
    box("back", -0.225, 0.225, 0.22, 0.26, 0.46, 0.82, wood)
    for i, (x, y) in enumerate(((-0.2, -0.23), (0.2, -0.23), (-0.2, 0.23), (0.2, 0.23))):
        box("leg %d" % i, x - 0.02, x + 0.02, y - 0.02, y + 0.02, 0.0, 0.42, wood)
    out["chair"] = os.path.join(folder, "example_chair.glb")
    bpy.ops.export_scene.gltf(filepath=out["chair"], export_format="GLB")
    # table 160 x 90 x 74 cm
    bpy.ops.wm.read_factory_settings(use_empty=True)
    box("top", -0.8, 0.8, -0.45, 0.45, 0.71, 0.74, (0.8, 0.72, 0.6))
    for i, (x, y) in enumerate(((-0.74, -0.39), (0.74, -0.39), (-0.74, 0.39), (0.74, 0.39))):
        box("leg %d" % i, x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0.0, 0.71, (0.2, 0.2, 0.2))
    out["table"] = os.path.join(folder, "example_table.glb")
    bpy.ops.export_scene.gltf(filepath=out["table"], export_format="GLB")
    return out


def _make_picture(path):
    import bpy
    import numpy as np
    w, h = 400, 300
    ys, xs = np.mgrid[0:h, 0:w]
    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., 0] = 0.95
    img[..., 1] = 0.8 - 0.3 * (ys / h)
    img[..., 2] = 0.3 + 0.5 * (ys / h)
    sun = (xs - 260) ** 2 + (ys - 110) ** 2 < 45 ** 2
    img[sun, :3] = (1.0, 0.85, 0.3)
    hill = ys > 200 + 30 * np.sin(xs / 60.0)
    img[hill, :3] = (0.25, 0.45, 0.3)
    im = bpy.data.images.new("Example picture", w, h, alpha=True)
    im.pixels.foreach_set(img[::-1].ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def build(out_path=None, render=False):
    import bpy
    hp = _hp()
    work = tempfile.mkdtemp(prefix="hp_example_")
    models = _make_models(work)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    report = {}

    # outer walls: drawn on the outside face, clockwise, 30 cm thick, wall extends inwards
    report["outer"] = hp.draw_walls([[0, 0], [0, 720], [960, 720], [960, 0]], thickness_cm=30, closed=True,
                                    align="left", name="Outer walls")
    # inside: x 30..930, y 30..690. Inner walls (12 cm), centre lines
    hp.draw_walls([[560, 30], [560, 690]], thickness_cm=12, name="Wall living room-bedroom")
    hp.draw_walls([[566, 400], [930, 400]], thickness_cm=12, name="Wall bedroom-bathroom")
    hp.draw_walls([[30, 220], [294, 220]], thickness_cm=12, name="Wall hall")    # ends at the next wall: no overlap
    hp.draw_walls([[300, 30], [300, 226]], thickness_cm=12, name="Wall hall-living room")
    # doors and windows (segment 0 of the outer walls is the left side, going up)
    hp.add_opening("Outer walls", 1, 320, 210, 210, kind="door", label="Patio door")

    hp.add_room("Living Room", [[30, 226], [306, 226], [306, 30], [554, 30], [554, 690], [30, 690]])
    hp.add_room("Hall", [[30, 30], [294, 30], [294, 214], [30, 214]])
    hp.add_room("Bedroom", [[566, 406], [930, 406], [930, 690], [566, 690]])
    hp.add_room("Bathroom", [[566, 30], [930, 30], [930, 394], [566, 394]])

    # windows (Geometry Nodes): one house style for all, the small bathroom window has one casement
    hp.set_style("Windows", casements=2, horizontal_bars=1)
    report["windows"] = [
        hp.add_window("Outer walls", 1, 80, width_cm=140, height_cm=130, sill_cm=85)["object"],     # living room, top
        hp.add_window("Outer walls", 1, 700, width_cm=140, height_cm=130, sill_cm=85)["object"],    # bedroom
        hp.add_window("Outer walls", 2, 460, width_cm=60, height_cm=60, sill_cm=150, casements=1,
                      horizontal_bars=0)["object"],                                              # bathroom
        hp.add_window("Outer walls", 0, 320, width_cm=120, height_cm=130, sill_cm=85)["object"],    # living room, left
    ]

    # doors (Geometry Nodes). Interior doors share one house style; the front door has its own.
    hp.set_style("Interior doors", style="Panels", panels=2)
    hp.create_material("Front door green", "#3f5b4a", 0.4)
    hp.set_style("Front door", style="Panels", panels=3, leaf_material="MAT Front door green")
    report["doors"] = [
        hp.add_door("Outer walls", 3, 700, width_cm=100, opens_into="Hall", hinge="right",
                    house_style="Front door")["object"],                        # bottom wall, x 160..260
        hp.add_door("Wall living room-bedroom", 0, 480, opens_into="Bedroom")["object"],
        hp.add_door("Wall bedroom-bathroom", 0, 30, width_cm=80, opens_into="Bathroom", hinge="right")["object"],
        hp.add_door("Wall hall-living room", 0, 60, opens_into="Living Room")["object"],
    ]

    # skirting in every room (it stops at the doors), ceiling trim in the living room
    report["skirting"] = hp.add_skirting()["objects"]
    report["ceiling_trim"] = hp.add_ceiling_trim("Living Room")["objects"]

    # kitchen along the hall wall, on the living room side: drawers, sink, dishwasher and oven,
    # with wall cabinets above
    report["kitchen"] = hp.add_kitchen("Wall hall", 0, 0, [(60, "Drawers"), (60, "Sink"), (60, "Dishwasher"), (60, "Oven")],
                                       wall_modules=[60, 60, 60, 60], room="Living Room")["kitchen"]

    # furniture
    report["table"] = hp.place_product("Dining table 160", "Living Room", (160, 90, 74), model_path=models["table"],
                                       location_cm=(170, 560))
    for i, (x, y, r) in enumerate(((130, 488, 0), (210, 488, 0), (130, 632, 180), (210, 632, 180))):
        hp.place_product("Dining chair", "Living Room", (45, 52, 82), model_path=models["chair"],
                         location_cm=(x, y), rotation_deg=r)
    for o in bpy.data.objects:
        if o.name.startswith("Dining chair"):
            o["hp_allow_overlap"] = True          # chairs may go under the table
    hp.place_product("3-seat sofa", "Living Room", (220, 95, 82), location_cm=(500, 150), rotation_deg=90)
    hp.place_product("Coffee table", "Living Room", (100, 60, 45), location_cm=(400, 330))
    hp.place_product("Double bed 160", "Bedroom", (160, 200, 45), location_cm=(820, 560), rotation_deg=90)
    hp.place_product("Bedside table", "Bedroom", (40, 35, 50), location_cm=(905, 452))
    hp.place_product("Shower 90", "Bathroom", (90, 90, 200), location_cm=(880, 80), group="Fixtures")
    hp.place_product("Washbasin cabinet", "Bathroom", (60, 45, 85), location_cm=(700, 55), group="Fixtures")

    # variant: two wardrobe options in the bedroom
    sel = hp.create_selector("Wardrobe", "Bedroom", ["Two doors 100", "Sliding doors 200"])["selector"]
    # (parametric wardrobes: hinged doors on the top wall, or sliding doors on the bathroom wall,
    # beside the bathroom door)
    a = hp.add_wardrobe("Outer walls", 1, 580, [50, (50, "Shelves")], room="Bedroom")
    b = hp.add_wardrobe("Wall bedroom-bathroom", 0, 125, [100, (75, "Drawers")], doors="Sliding", room="Bedroom")
    report["wardrobes"] = [a["wardrobe"], b["wardrobe"]]
    hp.add_to_option(sel, 0, a["objects"])
    hp.add_to_option(sel, 1, b["objects"])
    hp.set_variant(sel, 0)

    # materials: floors and walls (panel: Materials), and the kitchen fronts (panel: Kitchen)
    hp.create_material("Oak floor", "#b89466", 0.6)
    hp.create_material("Grey stone floor", "#9c9a94", 0.4)
    hp.create_material("Warm white", "#efece4", 0.4)
    hp.create_material("Sage green", "#8fa58c", 0.45)
    # floors and walls per room: oak in the whole house, stone in the bathroom, a green living room
    hp.set_room_surface("floor", "MAT Oak floor")
    hp.set_room_surface("floor", "MAT Grey stone floor", room="Bathroom")
    hp.create_color("Living room green", ncs="NCS S 2010-G30Y")
    hp.set_room_surface("walls", "MAT Living room green", room="Living Room")
    hp.set_style("Kitchen", front_material="MAT Warm white", plinth_material="MAT Warm white")

    # a picture on the living room's left wall (wall face at x = 30, facing +x)
    pic = os.path.join(work, "example_picture.png")
    _make_picture(pic)
    hp.place_picture("Sunset", pic, (40, 30), room="Living Room", location_cm=(30, 400, 150), rotation_deg=-90)

    hp.create_all_room_cameras()
    hp.create_plan_camera()
    hp.view_camera("Camera · Living Room")
    hp.setup_lighting()
    report["collisions"] = hp.collisions()
    report["describe"] = hp.describe()

    if out_path:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out_path))
        report["saved"] = os.path.abspath(out_path)
    if render:
        report["render"] = hp.render(os.path.splitext(out_path)[0] + ".png", samples=32, resolution=(1200, 800))
    return report


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = args[0] if args and not args[0].startswith("-") else os.path.join(HERE, "example_house.blend")
    r = build(out, render="--render" in args)
    print("Example house:", r.get("saved"), "| collisions:", r["collisions"])
    sys.stdout.flush()
