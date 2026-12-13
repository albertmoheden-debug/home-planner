# SPDX-License-Identifier: GPL-3.0-or-later
"""The sky: a real sky image (HDRI) lights the house, in the Materials view and in renders.

Two skies come with Home Planner (CC0, from Poly Haven). Skies fetched with
tools/fetch_polyhaven.py into Documents\\Home Planner\\assets show up too.
"""

import glob
import math
import os

import bpy

from . import shots, util
from .util import HPError

HERE = os.path.dirname(os.path.abspath(__file__))
BUNDLED = {"Day, light clouds": "kloofendal_48d_partly_cloudy_puresky_2k.hdr",
           "Sunset": "belfast_sunset_puresky_2k.hdr"}
P_SKY = "hp_sky"
WORLD = "Sky"
SUN = "Sun · Sky"


def user_folder():
    return os.path.join(os.path.expanduser("~"), "Documents", "Home Planner", "assets")


def bundled_path(*parts):
    return os.path.join(HERE, "assets", *parts)


def skies():
    """The skies to choose from: the bundled ones, then .hdr/.exr files in the user's assets folder."""
    out = [{"name": n, "path": bundled_path("skies", f), "bundled": True} for n, f in BUNDLED.items()]
    found = glob.glob(os.path.join(user_folder(), "*.hdr")) + glob.glob(os.path.join(user_folder(), "*.exr"))
    for p in sorted(found):
        if os.path.basename(p) not in BUNDLED.values():
            name = os.path.splitext(os.path.basename(p))[0].replace("_", " ")
            out.append({"name": name, "path": p, "bundled": False})
    return util.report(skies=out)


def _find(sky):
    if os.path.isfile(sky):
        return os.path.abspath(sky), os.path.splitext(os.path.basename(sky))[0].replace("_", " ")
    for s in skies()["skies"]:
        if s["name"].lower() == sky.lower():
            return s["path"], s["name"]
    raise HPError("No sky '%s'. skies() lists them; a path to an .hdr file works too." % sky)


def _views():
    wm = bpy.context.window_manager
    for w in (wm.windows if wm else []):
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                yield a


def _state():
    return util.get_json(bpy.context.scene, P_SKY, None)


def sky_info():
    """The sky now in use (name, sun_from, sun_height, ...), or sky None for the file's own light."""
    s = _state()
    return util.report(sky=s and {k: v for k, v in s.items() if k not in ("hidden_suns", "image_sun")})


def set_sky(sky, sun_from_deg=None, sun_height_deg=None, strength=2.0, sun_energy=4.0):
    """Light the house with a real sky, in the Materials view and in renders. Stays until
    clear_sky().

    sky: a name from skies() ('Day, light clouds', 'Sunset') or a path to an .hdr file.
    sun_from_deg: where the sun comes from, 0 = +x, 90 = +y (the image's own sun if None).
    Point it through a window. sun_height_deg: the sharp sun lamp's height above the horizon
    (15-25 gives long patches of sun on the floor). strength: the sky's brightness.
    sun_energy: the sun lamp (0 = none, only the sky).
    The file's own suns are switched off meanwhile; its lamps stay on.
    """
    sc = bpy.context.scene
    path, name = _find(sky)
    state = _state() or {}
    if not state:   # remember the file's own light for clear_sky
        state["before_world"] = sc.world.name if sc.world else None
        state["hidden_suns"] = [o.name for o in sc.objects
                                if o.type == "LIGHT" and o.data.type == "SUN" and not o.hide_render and o.name != SUN]
    if state.get("path") != path:
        state["image_sun"] = list(shots._sun_in_image(path))
    az0, el0 = state["image_sun"]
    want = az0 if sun_from_deg is None else float(sun_from_deg)
    el = (state.get("sun_height") if sun_from_deg is not None and sun_height_deg is None and state.get("path") == path
          else sun_height_deg)
    el = min(max(el if el is not None else min(el0, 35.0), 2.0), 85.0)
    w = bpy.data.worlds.get(WORLD)
    if w is None or state.get("path") != path:
        w = shots._hdri_world(path, az0 - want, strength, name=WORLD)
    mp = next(n for n in w.node_tree.nodes if n.type == "MAPPING")
    mp.inputs["Rotation"].default_value[2] = math.radians(az0 - want)
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs["Strength"].default_value = strength
    sc.world = w
    for n in state["hidden_suns"]:
        o = bpy.data.objects.get(n)
        if o:
            o.hide_render = o.hide_viewport = True
    sun = bpy.data.objects.get(SUN)
    if sun_energy > 0:
        if sun is None:
            sun = bpy.data.objects.new(SUN, bpy.data.lights.new(SUN, "SUN"))
            (bpy.data.collections.get("Lights") or sc.collection).objects.link(sun)
            sun.data.angle = math.radians(1.5)
            sun.data.color = (1.0, 0.96, 0.9)
        d = shots._direction(want, el)
        sun.data.energy = sun_energy
        sun.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        sun.location = d * 15.0     # above the house, on the line the light comes along
    elif sun is not None:
        bpy.data.lights.remove(sun.data)
    for a in _views():
        a.spaces.active.shading.use_scene_world = True
        a.spaces.active.shading.use_scene_lights = True
        a.tag_redraw()
    state.update(path=path, name=name, sun_from=round(want, 1), sun_height=round(el, 1),
                 strength=strength, sun_energy=sun_energy)
    util.set_json(sc, P_SKY, state)
    return util.report(sky=name, sun_from_deg=round(want, 1), sun_height_deg=round(el, 1),
                       note="Materials view and renders use the sky now. clear_sky() goes back.")


def clear_sky():
    """Back to the file's own light: its world and suns."""
    sc = bpy.context.scene
    state = _state()
    if not state:
        return util.report(cleared=False)
    sc.world = bpy.data.worlds.get(state.get("before_world") or "")
    for n in state.get("hidden_suns", []):
        o = bpy.data.objects.get(n)
        if o:
            o.hide_render = o.hide_viewport = False
    sun = bpy.data.objects.get(SUN)
    if sun is not None:
        bpy.data.lights.remove(sun.data)
    for a in _views():
        a.spaces.active.shading.use_scene_world = False
        a.tag_redraw()
    del sc[P_SKY]
    return util.report(cleared=True)
