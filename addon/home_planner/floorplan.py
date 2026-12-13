# SPDX-License-Identifier: GPL-3.0-or-later
"""Floor plan as a background image: add, calibrate scale, convert pixels to cm, find walls.

Pixel coordinates are measured from the image's top-left corner, x to the right and
y downwards, exactly as an image viewer shows them. Plan coordinates in cm have x to the
right and y upwards, with (0, 0) at the calibration origin.
"""

import os

import bpy

from . import util
from . import naming as N
from .util import HPError


def _plan(name=None):
    if name:
        return util.obj(name)
    for o in bpy.data.objects:
        if o.get(N.P_KIND) == "floorplan":
            return o
    raise HPError("No floor plan in this file. Use add_floorplan first.")


def add_floorplan(image_path, name="Floor Plan", opacity=0.5):
    """Show a floor plan image flat on the floor as a reference (not rendered)."""
    path = os.path.abspath(image_path)
    if not os.path.isfile(path):
        raise HPError("Image not found: %s" % path)
    img = bpy.data.images.load(path, check_existing=True)
    w, h = img.size
    if not w or not h:
        raise HPError("Blender could not read the image: %s" % path)
    o = bpy.data.objects.new(util.unique_object_name(name), None)
    o.empty_display_type = "IMAGE"
    o.data = img
    o.empty_image_offset = (0.0, -1.0)     # top-left corner of the image at the object origin
    o.use_empty_image_alpha = True
    o.color[3] = opacity
    o.empty_image_depth = "BACK"
    o.show_empty_image_perspective = True
    o.hide_render = True
    o.hide_select = True
    o[N.P_KIND] = "floorplan"
    o["hp_image_px"] = [w, h]
    o["hp_origin_px"] = [0.0, 0.0]
    util.get_collection(N.REFERENCES).objects.link(o)
    _apply(o, 1.0)  # 1 cm per pixel until calibrated
    return util.report(object=o.name, image=path, size_px=[w, h],
                       note="Not calibrated yet: run calibrate_floorplan with two points and a known length.")


def _apply(o, cm_per_px):
    w, h = o["hp_image_px"]
    ox, oy = o["hp_origin_px"]
    o[N.P_CM_PER_PX] = cm_per_px
    s = cm_per_px * util.CM                       # metres per pixel
    o.empty_display_size = max(w, h) * s
    # image corner (0, 0) sits at the object origin; move it so the origin pixel lands on (0, 0)
    o.location = (-ox * s, oy * s, -0.001)


def calibrate_floorplan(p1_px, p2_px, length_cm, origin_px=None, name=None):
    """Set the scale from two points whose real distance is known (e.g. a dimension line).

    origin_px (optional) is the pixel that becomes (0, 0) in plan coordinates, usually an
    outer corner of the house. Returns the scale and the image size in cm.
    """
    o = _plan(name)
    dx = p2_px[0] - p1_px[0]
    dy = p2_px[1] - p1_px[1]
    dist = (dx * dx + dy * dy) ** 0.5
    if dist < 5:
        raise HPError("The two calibration points are too close (%.1f px)" % dist)
    if length_cm <= 0:
        raise HPError("length_cm must be positive")
    if origin_px is not None:
        o["hp_origin_px"] = [float(origin_px[0]), float(origin_px[1])]
    k = float(length_cm) / dist
    _apply(o, k)
    util.set_json(o, "hp_calibration", {"p1_px": list(p1_px), "p2_px": list(p2_px), "length_cm": float(length_cm)})
    w, h = o["hp_image_px"]
    return util.report(object=o.name, cm_per_px=round(k, 4), image_size_cm=[round(w * k, 1), round(h * k, 1)],
                       origin_px=list(o["hp_origin_px"]))


def px_to_cm(points_px, name=None):
    """Convert floor plan pixels to plan coordinates in cm (ready for draw_walls)."""
    o = _plan(name)
    k = o.get(N.P_CM_PER_PX, 1.0)
    ox, oy = o["hp_origin_px"]
    return [[round((x - ox) * k, 1), round((oy - y) * k, 1)] for x, y in points_px]


def cm_to_px(points_cm, name=None):
    o = _plan(name)
    k = o.get(N.P_CM_PER_PX, 1.0)
    ox, oy = o["hp_origin_px"]
    return [[round(x / k + ox, 1), round(oy - y / k, 1)] for x, y in points_cm]


def set_opacity(opacity, name=None):
    o = _plan(name)
    o.color[3] = max(0.0, min(1.0, opacity))
    return util.report(object=o.name, opacity=o.color[3])


def _gray(img):
    import numpy as np
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[::-1]          # top row first, like an image viewer
    a = px[..., 3:4]
    rgb = px[..., :3] * a + (1 - a)         # transparent = white paper
    return rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def _wall_pieces(mask, min_run, min_thickness, axis):
    """Group long straight dark runs into wall pieces.

    For axis=0 the runs go down image columns (vertical walls); for axis=1 along rows.
    Runs in neighbouring columns that overlap along their length form one piece. Returns
    pieces as dicts with the two faces (from/to, across the wall) and the span (along it).
    """
    import numpy as np
    m = mask if axis == 0 else mask.T
    H, W = m.shape
    open_groups, done = [], []
    for x in range(W):
        col = m[:, x].astype(np.int8)
        runs = []
        if col.any():
            d = np.diff(np.concatenate(([0], col, [0])))
            starts = np.flatnonzero(d == 1)
            ends = np.flatnonzero(d == -1)
            runs = [(int(s), int(e)) for s, e in zip(starts, ends) if e - s >= min_run]
        still = []
        used = set()
        for g in open_groups:
            best = None
            for i, (s, e) in enumerate(runs):
                if i in used:
                    continue
                ov = min(e, g["s1"]) - max(s, g["s0"])
                if ov >= 0.5 * min(e - s, g["s1"] - g["s0"]):
                    best = i
                    break
            if best is None:
                done.append(g)
                continue
            used.add(best)
            s, e = runs[best]
            g["x1"] = x
            g["s0"], g["s1"] = min(g["s0"], s), max(g["s1"], e)
            g["px"] += e - s
            g["longest"] = max(g["longest"], e - s)
            still.append(g)
        for i, (s, e) in enumerate(runs):
            if i not in used:
                still.append({"x0": x, "x1": x, "s0": s, "s1": e, "px": e - s, "longest": e - s})
        open_groups = still
    done += open_groups
    return [g for g in done if g["x1"] - g["x0"] + 1 >= min_thickness]


def find_wall_lines(image_path=None, name=None, dark=0.45, min_run_fraction=0.03, min_thickness_px=4):
    """Propose straight wall pieces in a floor plan image.

    Finds dark bands that run straight up/down ('vertical') or left/right ('horizontal')
    for at least min_run_fraction of the image size. Each piece gives both wall faces in
    pixels (from_px, to_px: x for vertical walls, y for horizontal) and where it starts and
    ends along its length (span_px). Use these numbers to read exact corner coordinates
    instead of guessing from the picture. Thin lines (windows, furniture) are skipped.
    """
    if image_path:
        img = bpy.data.images.load(os.path.abspath(image_path), check_existing=True)
        plan = None
    else:
        plan = _plan(name)
        img = plan.data
    g = _gray(img)
    H, W = g.shape
    mask = g < dark
    out = {}
    for label, axis, length in (("vertical", 0, H), ("horizontal", 1, W)):
        pieces = _wall_pieces(mask, max(30, int(length * min_run_fraction)), min_thickness_px, axis)
        lines = [{"from_px": g["x0"], "to_px": g["x1"] + 1, "center_px": round((g["x0"] + g["x1"] + 1) / 2, 1),
                  "thickness_px": g["x1"] + 1 - g["x0"], "span_px": [g["s0"], g["s1"]],
                  "length_px": g["s1"] - g["s0"]} for g in pieces]
        lines.sort(key=lambda l: (-l["length_px"], -l["thickness_px"]))
        kept = []
        for l in lines:     # drop pieces lying inside a longer piece of the same wall
            inside = any(k["from_px"] - 2 <= l["from_px"] and l["to_px"] <= k["to_px"] + 2 and
                         k["span_px"][0] - 2 <= l["span_px"][0] and l["span_px"][1] <= k["span_px"][1] + 2
                         for k in kept)
            if not inside:
                kept.append(l)
        kept.sort(key=lambda l: (l["from_px"], l["span_px"][0]))
        out[label] = kept
    res = {"image_size_px": [W, H], "vertical": out["vertical"], "horizontal": out["horizontal"],
           "note": "vertical lines give x pixels, horizontal lines give y pixels; from/to are the two wall faces"}
    calibrated = plan is not None and plan.get("hp_calibration") is not None
    k = plan[N.P_CM_PER_PX] if calibrated else None
    # the house: the box of the two longest vertical and two longest horizontal pieces
    longest_v = sorted(res["vertical"], key=lambda l: -l["length_px"])[:2]
    longest_h = sorted(res["horizontal"], key=lambda l: -l["length_px"])[:2]
    box = None
    if len(longest_v) == 2 and len(longest_h) == 2:
        box = (min(l["from_px"] for l in longest_v), max(l["to_px"] for l in longest_v),
               min(l["from_px"] for l in longest_h), max(l["to_px"] for l in longest_h))
    for label in ("vertical", "horizontal"):
        for v in res[label]:
            v["thickness_cm"] = round(v["thickness_px"] * k, 1) if k else None
            flags = []
            if k and v["thickness_cm"] > 40:
                flags.append("thicker than 40 cm: probably a fireplace, a wardrobe or a chimney, not a wall")
            if box:
                c = v["center_px"]
                a0, a1 = v["span_px"]
                across = (box[0], box[1]) if label == "vertical" else (box[2], box[3])
                along = (box[2], box[3]) if label == "vertical" else (box[0], box[1])
                if c < across[0] - 5 or c > across[1] + 5 or a1 < along[0] - 5 or a0 > along[1] + 5:
                    flags.append("outside the house: probably text or a dimension line")
            if flags:
                v["flag"] = "; ".join(flags)
    if not k:
        res["note"] += ". thickness_cm is empty until calibrate_floorplan: the pixel count is not cm"
    return util.report(**res)


def check_scale(pairs, name=None, tolerance_pct=1.0):
    """Check printed dimensions on the plan against each other before trusting the scale.

    pairs: [[p1_px, p2_px, length_cm], ...], for example the dimension lines of three rooms.
    Returns cm per pixel for each pair, how far each is from the median (and from the current
    calibration, if any), and which disagree by more than tolerance_pct. Plans often have an
    overall outside dimension that does not match their own room dimensions: calibrate on a
    room dimension that agrees with the others.
    """
    if not pairs or len(pairs) < 2:
        raise HPError("Give at least two dimensions: [[p1_px, p2_px, length_cm], ...]")
    rows = []
    for p1, p2, cm in pairs:
        d = ((p2[0] - p1[0]) ** 2 + (p2[1] - p1[1]) ** 2) ** 0.5
        if d < 5 or cm <= 0:
            raise HPError("Each pair needs two points at least 5 px apart and a positive length")
        rows.append({"p1_px": list(p1), "p2_px": list(p2), "length_cm": float(cm), "cm_per_px": float(cm) / d})
    ks = sorted(r["cm_per_px"] for r in rows)
    n = len(ks)
    median = ks[n // 2] if n % 2 else (ks[n // 2 - 1] + ks[n // 2]) / 2
    try:
        cal = _plan(name).get("hp_calibration") and _plan(name).get(N.P_CM_PER_PX)
    except HPError:
        cal = None
    for r in rows:
        r["off_median_pct"] = round((r["cm_per_px"] / median - 1) * 100, 2)
        if cal:
            r["off_calibration_pct"] = round((r["cm_per_px"] / cal - 1) * 100, 2)
        r["agrees"] = abs(r["off_median_pct"]) <= tolerance_pct
        r["cm_per_px"] = round(r["cm_per_px"], 4)
    bad = [r for r in rows if not r["agrees"]]
    return util.report(median_cm_per_px=round(median, 4), calibration_cm_per_px=round(cal, 4) if cal else None,
                       dimensions=rows, disagree=len(bad),
                       note="Calibrate on a dimension that agrees with the others." if bad else "The dimensions agree.")


def check_against_plan(path, opacity=0.6, resolution_px=1600):
    """Render the walls in red over the floor plan, seen from above, to check them against it.

    Look at the picture with the person: every red wall should sit on the plan's walls.
    Nothing in the file changes (what the picture needs is removed again).
    """
    import numpy as np
    from . import cameras
    o = _plan()
    if not o.get("hp_calibration"):
        raise HPError("Calibrate the floor plan first (calibrate_floorplan)")
    sc = bpy.context.scene
    cam = cameras.create_plan_camera()["object"]
    walls_ = [x for x in bpy.data.objects if x.type == "MESH" and
              (x.get(N.P_KIND) == "wall" or x.get("hp_wall_surface")) and x.visible_get()]
    if not walls_:
        raise HPError("No walls to check yet")
    w, h = o["hp_image_px"]
    s = o[N.P_CM_PER_PX] * util.CM
    x0, y1 = o.location.x, o.location.y
    me = bpy.data.meshes.new("hp plan check")
    me.from_pydata([(x0, y1 - h * s, -0.002), (x0 + w * s, y1 - h * s, -0.002), (x0 + w * s, y1, -0.002),
                    (x0, y1, -0.002)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    mat = bpy.data.materials.new("hp plan check")
    mat.use_nodes = True
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = o.data
    mat.node_tree.nodes.active = tex
    me.materials.append(mat)
    plane = bpy.data.objects.new("hp plan check", me)
    sc.collection.objects.link(plane)
    disp = sc.display.shading
    r = sc.render
    hidden = {x.name: x.hide_render for x in bpy.data.objects}
    old = (r.engine, sc.camera, r.filepath, r.resolution_x, r.resolution_y, r.film_transparent,
           r.image_settings.color_mode, disp.color_type, disp.light, disp.single_color[:])
    tmp = [os.path.splitext(os.path.abspath(path))[0] + suffix for suffix in (" - plan.png", " - walls.png")]
    out = os.path.abspath(path)
    try:
        r.engine = "BLENDER_WORKBENCH"
        sc.camera = bpy.data.objects[cam]
        disp.light = "FLAT"
        r.resolution_x = r.resolution_y = int(resolution_px)
        r.image_settings.file_format = "PNG"
        r.image_settings.color_mode = "RGBA"
        wall_names = {x.name for x in walls_}
        for step, (keep, mode, transparent) in enumerate(((({plane.name}), "TEXTURE", False),
                                                          (wall_names, "SINGLE", True))):
            for x in bpy.data.objects:
                x.hide_render = x.name not in keep and x.type != "CAMERA"
            disp.color_type = mode
            disp.single_color = (0.85, 0.1, 0.1)
            r.film_transparent = transparent
            r.filepath = tmp[step]
            bpy.ops.render.render(write_still=True)
        imgs = [bpy.data.images.load(p) for p in tmp]
        a, b = (np.array(i.pixels[:], dtype=np.float32).reshape(-1, 4) for i in imgs)
        k = b[:, 3:4] * max(0.0, min(1.0, opacity))
        res = a.copy()
        res[:, :3] = a[:, :3] * (1 - k) + b[:, :3] * k
        res[:, 3] = 1.0
        imgs[0].pixels.foreach_set(res.ravel())
        imgs[0].filepath_raw = out
        imgs[0].file_format = "PNG"
        imgs[0].save()
        for i in imgs:
            bpy.data.images.remove(i)
    finally:
        (r.engine, sc.camera, r.filepath, r.resolution_x, r.resolution_y, r.film_transparent,
         r.image_settings.color_mode, disp.color_type, disp.light, single) = old
        disp.single_color = single
        for x in bpy.data.objects:
            if x.name in hidden:
                x.hide_render = hidden[x.name]
        bpy.data.objects.remove(plane)
        bpy.data.meshes.remove(me)
        bpy.data.materials.remove(mat)
        for p in tmp:
            if os.path.isfile(p):
                os.remove(p)
    return util.report(image=out, camera=cam, walls=len(walls_),
                       note="Red = the model's walls over the plan. Every red wall should sit on a plan wall.")
