# SPDX-License-Identifier: GPL-3.0-or-later
"""Home Planner commands for the AI (through Blender MCP) and for the panel.

Use from Blender MCP's execute_blender_code:

    import bl_ext.user_default.home_planner.api as hp
    print(hp.help())
    print(hp.describe())

Every command takes centimetres and degrees and returns a plain dict that prints as JSON.
On a problem it raises HPError with a message written for the user.
"""

import datetime
import inspect
import json
import os

import bpy

from . import adopt, cameras, doors, floorplan, furniture, groups, measure, parts, products, surfaces, variants, walls
from . import finishes, focus, kitchens, leaves, mcpport, photomodel, shots, sky, trims, wardrobes, windows
from . import naming as N
from . import util
from .util import HPError  # noqa: F401  (re-exported)

# --- floor plan and walls
add_floorplan = floorplan.add_floorplan
calibrate_floorplan = floorplan.calibrate_floorplan
px_to_cm = floorplan.px_to_cm
cm_to_px = floorplan.cm_to_px
find_wall_lines = floorplan.find_wall_lines
check_scale = floorplan.check_scale
check_against_plan = floorplan.check_against_plan
locate_on_wall = walls.locate_on_wall
set_floorplan_opacity = floorplan.set_opacity
draw_walls = walls.draw_walls
add_opening = walls.add_opening
wall_info = walls.wall_info
add_room = walls.add_room
rooms = walls.rooms

# --- products and furniture
place_product = products.place_product
products_list = products.products
lock_to_floor = products.lock_to_floor
move_furniture = furniture.move_furniture
collisions = furniture.collisions

# --- measuring
distance = measure.distance
gap = measure.gap
size = measure.size

# --- cameras
create_room_camera = cameras.create_room_camera
create_all_room_cameras = cameras.create_all_room_cameras
create_plan_camera = cameras.create_plan_camera
cameras_list = cameras.cameras
view_camera = cameras.view_camera
leave_camera = cameras.leave_camera

# --- variants, materials, groups
create_selector = variants.create_selector
add_option = variants.add_option
add_to_option = variants.add_to_option
set_variant = variants.set_variant
selectors = variants.selectors
sync_selector = variants.sync
create_material = surfaces.create_material
create_color = finishes.create_color
create_wallpaper = finishes.create_wallpaper
add_wall_texture = finishes.add_wall_texture
set_wall_plaster = finishes.set_wall_plaster
surface_choices = finishes.choices
ncs_to_hex = finishes.ncs_to_hex
set_room_surface = finishes.set_room_surface
room_surfaces = finishes.room_surfaces
create_surface = surfaces.create_surface
add_surface_option = surfaces.add_surface_option
set_surface = surfaces.set_surface
surfaces_list = surfaces.surfaces
groups_list = groups.groups
show = groups.show

# --- parametric parts (Geometry Nodes): the wall opening decides where, the node inputs how they look
add_door = doors.add_door
door_info = doors.door_info
doors_list = doors.doors
add_window = windows.add_window
window_info = windows.window_info
windows_list = windows.windows
add_skirting = trims.add_skirting
add_ceiling_trim = trims.add_ceiling_trim
trim_info = trims.trim_info
trims_list = trims.trims
add_kitchen = kitchens.add_kitchen
kitchen_info = kitchens.kitchen_info
kitchens_list = kitchens.kitchens
remove_kitchen = kitchens.remove_kitchen
add_wardrobe = wardrobes.add_wardrobe
set_wardrobe = wardrobes.set_wardrobe
wardrobe_info = wardrobes.wardrobe_info
wardrobes_list = wardrobes.wardrobes
remove_wardrobe = wardrobes.remove_wardrobe
set_part = parts.set_part
reset_part = parts.reset_part
part_info = parts.part_info
set_style = parts.set_style
check = parts.check

# --- furniture modelled from a photo (no maker's model): parts in a draft, then one product
start_photo_model = photomodel.start_photo_model
photo_material = photomodel.photo_material
part_box = photomodel.part_box
part_board = photomodel.part_board
part_cushion = photomodel.part_cushion
part_post = photomodel.part_post
part_tube = photomodel.part_tube
part_lathe = photomodel.part_lathe
part_bowl = photomodel.part_bowl
remove_part = photomodel.remove_part
photo_model_info = photomodel.photo_model_info
photo_models = photomodel.photo_models
fit_group_to_size = photomodel.fit_group_to_size
size_from_photo = photomodel.size_from_photo
compare_with_photo = photomodel.compare_with_photo
finish_photo_model = photomodel.finish_photo_model

# --- pictures to order: a camera aimed at something, finished renders of every option
create_view_camera = shots.create_view_camera
check_view = shots.check_view
render_views = shots.render_views
contact_sheet = shots.contact_sheet
hdri_sun = shots.hdri_sun

# --- the sky: a real sky image lights the house (view and renders)
skies = sky.skies
set_sky = sky.set_sky
clear_sky = sky.clear_sky
sky_info = sky.sky_info

# --- what the person has chosen, and Focus (frame it, hide other rooms and ceilings)
def chosen():
    """What the person has chosen in Blender: kind 'house', 'room', 'furniture', 'selector' or 'part', and its name."""
    return util.report(**focus.target_from(bpy.context))


focus_on = focus.focus
unfocus = focus.unfocus
simple_outliner = focus.simple_outliner

# --- open and close hand-built doors (a wardrobe door, a cupboard front)
leaf_info = leaves.leaf_info
open_leaf = leaves.open_leaf

# --- houses built by hand
adopt_house = adopt.adopt_house
remove_adoption = adopt.remove_adoption

COMMANDS = [
    "new_house", "add_floorplan", "calibrate_floorplan", "find_wall_lines", "check_scale", "check_against_plan", "locate_on_wall", "px_to_cm", "cm_to_px", "set_floorplan_opacity",
    "draw_walls", "add_opening", "wall_info", "add_room", "rooms",
    "add_door", "door_info", "doors_list", "add_window", "window_info", "windows_list",
    "add_skirting", "add_ceiling_trim", "trim_info", "trims_list",
    "add_kitchen", "kitchen_info", "kitchens_list", "remove_kitchen",
    "add_wardrobe", "set_wardrobe", "wardrobe_info", "wardrobes_list", "remove_wardrobe",
    "set_part", "reset_part", "part_info", "set_style", "check",
    "place_product", "products_list", "lock_to_floor", "move_furniture", "collisions",
    "start_photo_model", "photo_material", "part_box", "part_board", "part_cushion", "part_post", "part_tube",
    "part_lathe", "part_bowl", "remove_part", "photo_model_info", "photo_models", "fit_group_to_size",
    "size_from_photo", "compare_with_photo", "finish_photo_model",
    "distance", "gap", "size",
    "create_room_camera", "create_all_room_cameras", "create_plan_camera", "cameras_list", "view_camera", "leave_camera",
    "create_selector", "add_option", "add_to_option", "set_variant", "selectors", "sync_selector",
    "create_material", "create_surface", "add_surface_option", "set_surface", "surfaces_list",
    "create_color", "create_wallpaper", "add_wall_texture", "set_wall_plaster", "surface_choices", "ncs_to_hex", "set_room_surface", "room_surfaces",
    "groups_list", "show", "adopt_house", "remove_adoption",
    "picture_from_photo", "place_picture", "straighten_photo",
    "create_view_camera", "check_view", "render_views", "contact_sheet", "hdri_sun",
    "skies", "set_sky", "clear_sky", "sky_info", "chosen", "focus_on", "unfocus", "simple_outliner", "leaf_info", "open_leaf",
    "setup_lighting", "backup", "render", "describe", "check_names", "connection",
]


def picture_from_photo(*args, **kw):
    from . import pictures
    return pictures.picture_from_photo(*args, **kw)


def place_picture(*args, **kw):
    from . import pictures
    return pictures.place_picture(*args, **kw)


def straighten_photo(*args, **kw):
    from . import pictures
    r = pictures.straighten_photo(*args, **kw)
    r.pop("_size", None)
    return r


def help(command=None):  # noqa: A001  (meant to shadow for the AI)
    """List the commands, or show one command's arguments and description."""
    g = globals()
    if command:
        f = g.get(command)
        if not callable(f):
            return "Unknown command '%s'. Commands: %s" % (command, ", ".join(COMMANDS))
        f = _target(f)
        return "%s%s\n\n%s" % (command, inspect.signature(f), inspect.getdoc(f) or "")
    lines = ["Home Planner commands (cm and degrees). hp.help('name') shows details.", ""]
    for c in COMMANDS:
        f = _target(g[c])
        doc = (inspect.getdoc(f) or "").split("\n")[0]
        lines.append("  %-24s %s" % (c, doc))
    return "\n".join(lines)


def _target(f):
    if f is picture_from_photo or f is place_picture or f is straighten_photo:
        from . import pictures
        return getattr(pictures, f.__name__)
    return f


def new_house(path, overwrite=False, discard_open=False):
    """Start a new, empty house file and save it at path, for example 'My House.blend' in the house folder.

    Refuses when something is built in the open file (anything but Blender's start cube,
    camera and light), unless discard_open=True: save it or ask the person first, because
    changes made through code are not always marked as unsaved. Refuses when path exists,
    unless overwrite=True.
    Units are set to centimetres. Backups work from now on, because the file is saved.
    """
    path = os.path.abspath(path)
    if not path.lower().endswith(".blend"):
        raise HPError("The path must end in .blend")
    built = [o.name for o in bpy.data.objects if o.name not in ("Cube", "Camera", "Light")]
    if built and not discard_open:
        raise HPError("The open file has %d objects (%s, ...): save it or ask the person, then pass "
                      "discard_open=True" % (len(built), built[0]))
    if os.path.exists(path) and not overwrite:
        raise HPError("%s already exists. Open it, or pass overwrite=True if the person says so" % path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.read_homefile(use_empty=True)
    us = bpy.context.scene.unit_settings
    us.system = "METRIC"
    us.scale_length = 1.0
    us.length_unit = "CENTIMETERS"
    bpy.ops.wm.save_as_mainfile(filepath=path)
    return util.report(file=path, note="An empty house. Next: add_floorplan, or adopt_house for a file built by hand.")


def backup(note=""):
    """Save a copy of the open .blend next to it before a change (the open file stays as it is)."""
    path = bpy.data.filepath
    if not path:
        raise HPError("Save the file once before making backups")
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H%M%S")
    base, ext = os.path.splitext(path)
    out = "%s - backup %s%s%s" % (base, stamp, (" " + note) if note else "", ext)
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    return util.report(backup=out)


def setup_lighting(sun_elevation_deg=40.0, sun_heading_deg=200.0, sky_strength=1.0):
    """Daylight for renders: a soft sky (world) and a sun. Safe to run again: it updates them."""
    import math
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.get("Home Planner Sky") or bpy.data.worlds.new("Home Planner Sky")
    sc.world = w
    if hasattr(w, "use_nodes") and not w.use_nodes:
        try:
            w.use_nodes = True
        except Exception:
            pass
    bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None) if w.node_tree else None
    if bg is not None:
        bg.inputs["Color"].default_value = (0.75, 0.82, 0.95, 1.0)
        bg.inputs["Strength"].default_value = sky_strength
    w.color = (0.75, 0.82, 0.95)
    sun = bpy.data.objects.get("Sun")
    if sun is None or sun.type != "LIGHT":
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        util.get_collection(N.CAMERAS).objects.link(sun)
    sun.data.energy = 3.0
    sun.data.angle = math.radians(2)
    sun.rotation_euler = (math.radians(90 - sun_elevation_deg), 0, math.radians(sun_heading_deg))
    sun.location = (0, 0, 10)
    return util.report(world=w.name, sun=sun.name)


def _has_light():
    sc = bpy.context.scene
    return sc.world is not None or any(o.type == "LIGHT" for o in sc.objects)


def render(path, camera=None, samples=64, resolution=(1600, 1000)):
    """Render a still with Cycles to a PNG file. The viewport keeps its fast preview."""
    sc = bpy.context.scene
    if not _has_light():
        setup_lighting()
    if camera:
        sc.camera = util.obj(camera)
    if sc.camera is None:
        raise HPError("No camera: create_room_camera first")
    old = (sc.render.engine, sc.render.filepath, sc.render.resolution_x, sc.render.resolution_y)
    try:
        sc.render.engine = "CYCLES"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        sc.render.resolution_x, sc.render.resolution_y = resolution
        sc.render.image_settings.file_format = "PNG"
        sc.render.filepath = os.path.abspath(path)
        bpy.ops.render.render(write_still=True)
    finally:
        sc.render.engine, sc.render.filepath, sc.render.resolution_x, sc.render.resolution_y = old
    return util.report(image=os.path.abspath(path), camera=sc.camera.name)


def check_names():
    """Report object and collection names that break the naming rules (docs/naming.md)."""
    bad = []
    for kind, coll in (("object", bpy.data.objects), ("collection", bpy.data.collections)):
        for x in coll:
            if x.name.startswith("hp "):
                continue
            p = N.check_name(x.name)
            if p:
                bad.append({kind: x.name, "problems": p})
    return util.report(problems=bad)


def describe():
    """A short summary of the house in Home Planner terms: rooms, walls, products, choices."""
    ws = [{"object": o.name, "segments": len(util.get_json(o, N.P_WALL, {}).get("points_cm", [])),
           "openings": len(util.get_json(o, N.P_WALL, {}).get("openings", []))}
          for o in bpy.data.objects if o.get(N.P_KIND) == "wall"]
    plans = [{"object": o.name, "cm_per_px": o.get(N.P_CM_PER_PX)} for o in bpy.data.objects
             if o.get(N.P_KIND) == "floorplan"]
    return util.report(file=bpy.data.filepath or "(not saved)", floor_plans=plans, walls=ws, rooms=walls.rooms(),
                       products=products.products(), cameras=cameras.cameras(), selectors=variants.selectors(),
                       surfaces=surfaces.surfaces())


def as_json(result):
    """Pretty JSON of a command result, for printing."""
    return json.dumps(result, ensure_ascii=False, indent=1)


def connection():
    """Which Blender this MCP connection reaches: the open file, the MCP port, and whether this
    window moved to another port because a first window had it. Ask this first when more than
    one Blender may be open, and change nothing until the file is the one the person means."""
    path = bpy.data.filepath
    return util.report(file=path or "(not saved)", name=os.path.basename(path) or "(not saved)",
                       is_dirty=bpy.data.is_dirty, mcp_port=mcpport.state["port"],
                       moved_from_port=mcpport.state["moved_from"], blender=bpy.app.version_string,
                       home_planner=_version())


def _version():
    import tomllib
    with open(os.path.join(os.path.dirname(__file__), "blender_manifest.toml"), "rb") as f:
        return tomllib.load(f)["version"]
