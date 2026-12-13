# SPDX-License-Identifier: GPL-3.0-or-later
"""One camera per room, a plan camera from above, and switching between them."""

import math

import bpy
from mathutils import Vector

from . import geom, util, walls
from . import naming as N
from .util import HPError

EYE_CM = 160.0
LENS_MM = 16.0
INSET_CM = 35.0


def _floor_samples(poly, step=0.25):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    out = []
    x = min(xs) + step / 2
    while x < max(xs):
        y = min(ys) + step / 2
        while y < max(ys):
            if geom.point_in_polygon((x, y), poly):
                out.append((x, y))
            y += step
        x += step
    return out


def _tall_furniture():
    """Footprints of furniture taller than a table (they hide the floor behind them)."""
    from . import furniture
    out = []
    for o in bpy.data.objects:
        if not (furniture.movable(o) and o.visible_get()) or furniture._owner(o.parent) is not None:
            continue
        for quad, z0, z1 in furniture.parts(o):
            if z1 - z0 > 1.0:
                out.append(quad)
    return out


def _sees(pos, s, edges, blockers):
    if any(geom.segments_cross(pos, s, a, b) for a, b in edges):
        return False
    for q in blockers:
        if any(geom.segments_cross(pos, s, q[i], q[(i + 1) % 4]) for i in range(4)):
            return False
    return True


def _best_view(poly, corners, hfov):
    """For each corner: stand just inside it, and count the floor it sees (walls of an L-shaped
    room and tall furniture hide some) within the lens' width. The corner seeing most wins."""
    c = geom.polygon_centroid(poly)
    n = len(poly)
    edges = [(poly[i], poly[(i + 1) % n]) for i in range(n)]
    blockers = _tall_furniture()
    samples = _floor_samples(poly)
    best = None
    for i in corners:
        p = poly[i % n]
        d_in = geom.add(geom.norm(geom.sub(poly[(i - 1) % n], p)), geom.norm(geom.sub(poly[(i + 1) % n], p)))
        if geom.length(d_in) < 1e-6:
            continue
        d_in = geom.norm(d_in)
        pos = geom.add(p, geom.mul(d_in, INSET_CM * util.CM * math.sqrt(2)))
        if not geom.point_in_polygon(pos, poly):
            pos = geom.add(p, geom.mul(geom.norm(geom.sub(c, p)), INSET_CM * util.CM * math.sqrt(2)))
            if not geom.point_in_polygon(pos, poly):
                continue
        if any(geom.point_in_polygon(pos, q) for q in blockers):
            continue
        seen = [s for s in samples if _sees(pos, s, edges, blockers)]
        if not seen:
            continue
        aim = (sum(s[0] for s in seen) / len(seen), sum(s[1] for s in seen) / len(seen))
        look = geom.norm(geom.sub(aim, pos))
        cos_half = math.cos(hfov / 2)
        score = sum(1 for s in seen if geom.dot(geom.norm(geom.sub(s, pos)), look) >= cos_half)
        if best is None or score > best[0]:
            best = (score, pos, aim)
    return best


def create_room_camera(room, eye_cm=EYE_CM, lens_mm=LENS_MM, corner=None):
    """Place a camera in a room corner at eye height, looking across the room.

    corner: index of the floor corner to stand in. Default: the corner that sees the most
    floor: in an L-shaped room the walls hide part of it, and a tall wardrobe hides what is
    behind it. The camera aims at the middle of what it sees.
    """
    poly = walls.room_polygon(room)
    if len(poly) > 2 and math.dist(poly[0], poly[-1]) < 1e-6:
        poly = poly[:-1]
    c = geom.polygon_centroid(poly)
    hfov = 2 * math.atan(18.0 / lens_mm)
    best = _best_view(poly, range(len(poly)) if corner is None else [corner], hfov)
    if best is not None:
        _score, pos, c = best
    else:
        p = poly[(corner or 0) % len(poly)]
        pos = geom.add(p, geom.mul(geom.sub(c, p), 0.5))
    name = N.camera_name(room)
    cam = bpy.data.objects.get(name)
    if cam is None:
        data = bpy.data.cameras.new(name)
        cam = bpy.data.objects.new(name, data)
        util.get_collection(N.CAMERAS, None).objects.link(cam)
    cam.data.lens = lens_mm
    cam.data.clip_start = 0.05
    cam.data.clip_end = 200
    eye = Vector((pos[0], pos[1], eye_cm * util.CM))
    target = Vector((c[0], c[1], 1.1))
    cam.location = eye
    cam.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    cam[N.P_KIND] = "camera"
    cam[N.P_ROOM] = room
    if bpy.context.scene.camera is None:
        bpy.context.scene.camera = cam
    bpy.context.view_layer.update()
    return util.report(object=cam.name, location_cm=util.to_cm(list(cam.location)), lens_mm=lens_mm)


def create_all_room_cameras():
    return util.report(cameras=[create_room_camera(r["room"])["object"] for r in walls.rooms()])


def create_plan_camera(margin_cm=100.0):
    """Orthographic camera looking straight down on the whole house."""
    objs = [o for o in bpy.data.objects if o.get(N.P_KIND) in {"wall", "floor"}]
    b = util.world_bounds(objs)
    if b is None:
        raise HPError("Nothing to frame yet: draw walls or add rooms first")
    lo, hi = b
    name = N.camera_name("Plan")
    cam = bpy.data.objects.get(name)
    if cam is None:
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        util.get_collection(N.CAMERAS, None).objects.link(cam)
    cam.data.type = "ORTHO"
    m = margin_cm * util.CM
    cam.data.ortho_scale = max(hi.x - lo.x, hi.y - lo.y) + 2 * m
    cam.location = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z + 10)
    cam.rotation_euler = (0, 0, 0)
    cam.data.clip_end = 100
    cam[N.P_KIND] = "camera"
    cam[N.P_ROOM] = "Plan"
    return util.report(object=cam.name, ortho_scale_m=round(cam.data.ortho_scale, 2))


def cameras():
    return [{"object": o.name, "room": o.get(N.P_ROOM), "active": bpy.context.scene.camera == o}
            for o in bpy.data.objects if o.type == "CAMERA"]


def view_camera(name):
    """Make a camera active and, if Blender has a window, look through it."""
    cam = util.obj(name)
    if cam.type != "CAMERA":
        raise HPError("'%s' is not a camera" % name)
    bpy.context.scene.camera = cam
    looked = False
    wm = bpy.context.window_manager
    for w in (wm.windows if wm else []):
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                r3d = a.spaces.active.region_3d
                r3d.view_perspective = "CAMERA"
                a.tag_redraw()
                looked = True
    return util.report(object=cam.name, looking_through=looked)


def leave_camera():
    """Stop looking through the camera: every 3D view goes back to the free view it had."""
    left = 0
    wm = bpy.context.window_manager
    for w in (wm.windows if wm else []):
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                r3d = a.spaces.active.region_3d
                if r3d.view_perspective == "CAMERA":
                    r3d.view_perspective = "PERSP"
                    a.tag_redraw()
                    left += 1
    return util.report(views=left)
