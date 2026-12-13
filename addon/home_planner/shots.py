# SPDX-License-Identifier: GPL-3.0-or-later
"""Pictures to order: a camera aimed at what the person wants to see, and finished renders of
every option of a choice (picture-wall layouts, wardrobes ...) as JPG files.

    hp.create_view_camera("Picture wall", look_at=["Selector · Pictures"], stand_cm=(264, 700),
                          fit=["Selector · Pictures", "Dining table", "Strelitzia"])
    hp.render_views("Camera · Picture wall", r"...\\renders\\picture wall", selector="Selector · Pictures")

What makes an interior picture look right (and what these commands do):
- vertical lines stay vertical: the camera is level and the framing is done with lens shift;
- eye height about 120-140 cm, a 20-35 mm lens on a full-frame sensor;
- AgX colour with a little more contrast, enough light bounces, denoising;
- exposure measured on a small test render, so a dark evening and a sunny day both come out
  right without guessing.
"""

import math
import os

import bpy
from mathutils import Vector

from . import util, variants
from . import naming as N
from .util import HPError

LOOKS = ("as_built", "daylight", "evening", "hdri")
SENSOR_MM = 36.0


# --- what to look at ------------------------------------------------------------------------

def _objects(names):
    """Objects from names of objects, collections or selectors (a selector: every option)."""
    out = []
    for n in names:
        o = bpy.data.objects.get(n)
        c = bpy.data.collections.get(n)
        if o is not None:
            if variants.is_selector(o):
                out.append(("selector", o))
            else:
                out.append(("objects", [o] + list(o.children_recursive)))
        elif c is not None:
            out.append(("objects", list(c.all_objects)))
        else:
            raise HPError("Nothing called '%s' (object, collection or selector)" % n)
    return out


def _visible_points(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objs:
        if o.type not in {"MESH", "CURVE", "FONT", "SURFACE", "META"}:
            continue
        if o.hide_render:
            continue
        ev = o.evaluated_get(dg)
        pts += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    return pts


def _selector_objects(e):
    """Objects switched by a selector (driven visibility), with their option index."""
    out = []
    for o in bpy.data.objects:
        ad = o.animation_data
        if ad and any(any(t.id == e for v in d.driver.variables for t in v.targets) for d in ad.drivers):
            out.append(o)
    return out


def _wanted(i, label, options):
    """Is option (i, label) among options (indices, labels or the name after ' · ')?"""
    if options is None:
        return True
    want = {str(x).strip().lower() for x in options}
    return str(i) in want or label.lower() in want or label.split(" · ", 1)[-1].lower() in want


def _points(names, options=None):
    """World points of everything named, for every option (or the given options) of any selector."""
    pts = []
    for kind, x in _objects(names):
        if kind == "objects":
            pts += _visible_points(x)
            continue
        e = x
        prop = variants._prop_of(e)
        keep = e[prop]
        objs = _selector_objects(e)
        try:
            for i, label in variants._items(e, prop):
                if not _wanted(i, label, options):
                    continue
                variants.set_variant(e.name, i)
                pts += _visible_points(objs)
        finally:
            variants.set_variant(e.name, keep)
    if not pts:
        raise HPError("Nothing visible to aim at in %s" % ", ".join(names))
    return pts


# --- the camera ---------------------------------------------------------------------------------

def create_view_camera(label, look_at, stand_cm, fit=None, eye_cm=130.0, aspect=(4, 5), margin=0.06,
                       lens_mm=None, options=None, room="below"):
    """A level camera 'Camera · <label>' standing at stand_cm (x, y) at eye height, turned towards
    look_at (objects, collections or selectors), and framed so everything in fit shows (default:
    look_at) in every option of a selector, with margin around it. Vertical lines stay vertical:
    the framing uses lens shift, not tilt. aspect (4, 5) is portrait, (3, 2) landscape.
    lens_mm fixes the lens; then fit is only used to aim it up or down. options: frame only for these
    options of a selector (indices or labels), e.g. to leave out a much bigger test layout.
    room: where most of the frame's spare height goes when what shows is wide: 'below' (default; the
    table or floor under a picture wall, not the ceiling), 'even' or 'above'."""
    if room not in ("below", "even", "above"):
        raise HPError("room is 'below', 'even' or 'above'")
    if len(stand_cm) != 2:
        raise HPError("stand_cm is (x, y) in cm")
    view_layer = bpy.context.view_layer
    view_layer.update()
    aim = _points(look_at, options)
    pts = _points(fit, options) if fit else aim
    eye = Vector((stand_cm[0] * util.CM, stand_cm[1] * util.CM, eye_cm * util.CM))
    lo = Vector([min(p[i] for p in aim) for i in range(3)])
    hi = Vector([max(p[i] for p in aim) for i in range(3)])
    centre = (lo + hi) / 2
    d = Vector((centre.x - eye.x, centre.y - eye.y))
    if d.length < 0.3:
        raise HPError("stand_cm is too close to what it should look at")
    yaw = math.atan2(d.y, d.x)
    fwd = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    right = Vector((math.sin(yaw), -math.cos(yaw), 0.0))
    xs, zs = [], []
    for p in pts:
        v = p - eye
        depth = v.dot(fwd)
        if depth < 0.05:
            raise HPError("Part of what should show is behind or beside the camera: stand further back")
        xs.append(v.dot(right) / depth)
        zs.append(v.z / depth)
    aw, ah = float(aspect[0]), float(aspect[1])
    # tangents of half the frame: across must hold the widest point, up/down the spread of zs
    half_x = max(abs(x) for x in xs) * (1 + margin)
    z_mid = (max(zs) + min(zs)) / 2
    half_z = (max(zs) - min(zs)) / 2 * (1 + margin)
    half_z = max(half_z, half_x * ah / aw)
    half_x = half_z * aw / ah
    portrait = ah >= aw
    half_big = half_z if portrait else half_x
    lens = lens_mm or (SENSOR_MM / 2) / half_big
    if lens_mm:   # fixed lens: the frame follows from it
        half_big = (SENSOR_MM / 2) / lens
        half_z = half_big if portrait else half_big * ah / aw
    spare = half_z - (max(zs) - min(zs)) / 2 * (1 + margin)
    if spare > 0 and room != "even":
        z_mid += -0.6 * spare if room == "below" else 0.6 * spare   # some room on the other side too
    name = N.join(N.CAMERA_PREFIX, label)
    cam = bpy.data.objects.get(name)
    if cam is None or cam.type != "CAMERA":
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        util.get_collection(N.CAMERAS).objects.link(cam)
    c = cam.data
    c.lens = lens
    c.sensor_width = SENSOR_MM
    c.sensor_fit = "VERTICAL" if portrait else "HORIZONTAL"
    c.sensor_height = SENSOR_MM
    c.shift_x = 0.0
    c.shift_y = z_mid / (2 * half_big)       # shift is a fraction of the larger side
    c.clip_start = 0.05
    c.clip_end = 300
    cam.location = eye
    cam.rotation_euler = (math.radians(90), 0.0, yaw - math.radians(90))
    cam[N.P_KIND] = "camera"
    cam["hp_aspect"] = [aw, ah]
    view_layer.update()
    warn = []
    if lens < 16:
        warn.append("%.0f mm is very wide: things at the edges stretch. Stand further back or fit less" % lens)
    if lens > 50:
        warn.append("%.0f mm is narrow: stand closer for a room-like picture" % lens)
    return util.report(object=cam.name, lens_mm=round(lens, 1), shift_y=round(c.shift_y, 3),
                       location_cm=util.to_cm(list(eye)), heading_deg=round(math.degrees(yaw), 1),
                       aspect=[aw, ah], warnings=warn)


# --- light and render settings -------------------------------------------------------------

def _set_enum(owner, prop, wanted):
    items = [i.identifier for i in owner.bl_rna.properties[prop].enum_items]
    for w in wanted:
        for i in items:
            if i == w or w.lower() in i.lower():
                setattr(owner, prop, i)
                return i
    return None


def _quality(sc, samples, preview):
    cy = sc.cycles
    sc.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for t in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
            try:
                prefs.compute_device_type = t
            except TypeError:
                continue
            prefs.refresh_devices()
            gpus = [d for d in prefs.devices if d.type == t]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type == t
                cy.device = "GPU"
                break
    except (KeyError, AttributeError):
        pass
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02 if preview else 0.01
    cy.use_denoising = True
    try:
        cy.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    cy.max_bounces = 12
    cy.diffuse_bounces = 6
    cy.glossy_bounces = 4
    cy.transmission_bounces = 12
    cy.transparent_max_bounces = 16
    cy.sample_clamp_indirect = 10.0
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    vs = sc.view_settings
    _set_enum(vs, "view_transform", ["AgX", "Filmic"])
    _set_enum(vs, "look", ["Medium High Contrast", "High Contrast"])


def _world(name, color, strength):
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    if not w.use_nodes:
        try:
            w.use_nodes = True
        except Exception:
            pass
    bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None)
    bg.inputs["Color"].default_value = (*color, 1.0)
    bg.inputs["Strength"].default_value = strength
    w.color = color
    return w


def _fill_light(sc, cam, target, energy, color):
    """A big soft light just behind and above the camera, aimed at what it looks at: the
    photographer's softbox. It lights walls and pictures evenly and is never seen itself."""
    a = bpy.data.objects.new("HP Fill light", bpy.data.lights.new("HP Fill light", "AREA"))
    sc.collection.objects.link(a)
    a.data.shape = "RECTANGLE"
    a.data.size, a.data.size_y = 2.0, 1.2
    a.data.energy = energy
    a.data.color = color
    fwd = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
    fwd.z = 0
    fwd.normalize()
    a.location = cam.matrix_world.translation - fwd * 0.4 + Vector((0, 0, 0.8))
    a.rotation_euler = (target - a.location).to_track_quat("-Z", "Y").to_euler()
    for attr in ("visible_camera", "visible_glossy"):
        if hasattr(a, attr):
            setattr(a, attr, False)
    return a


def _direction(az_deg, el_deg):
    """Unit vector towards azimuth (0 = +x, 90 = +y) and elevation, in degrees."""
    a, e = math.radians(az_deg), math.radians(el_deg)
    return Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))


def _sun_in_image(path):
    """Where the sun of an equirectangular sky image stands, as Blender shows it unrotated:
    (azimuth, elevation) in degrees, azimuth 0 = +x, 90 = +y. The brightest pixel is the sun."""
    import numpy as np
    img = bpy.data.images.load(path, check_existing=True)
    w, h = img.size
    a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[:, :, :3].sum(axis=2)
    y, x = np.unravel_index(int(np.argmax(a)), a.shape)
    u, v = (x + 0.5) / w, (y + 0.5) / h          # rows start at the bottom
    az = ((0.5 - u) * 360.0 + 180.0) % 360.0 - 180.0   # Blender: u = 0.5 - azimuth / 360
    return round(az, 1), round((v - 0.5) * 180.0, 1)


def hdri_sun(path):
    """Where the sun stands in a sky image (.hdr): azimuth_deg (0 = +x, 90 = +y, as Blender
    shows it unturned) and elevation_deg. render_views(look='hdri', sun_azimuth_deg=...) turns
    the sky so the sun comes from where you want."""
    if not os.path.isfile(path):
        raise HPError("No image at '%s'" % path)
    az, el = _sun_in_image(path)
    return util.report(azimuth_deg=az, elevation_deg=el)


def _hdri_world(path, rot_deg, strength, name="HP Sky"):
    """A world lit by the sky image, turned rot_deg about the vertical (sun moves by -rot_deg)."""
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    bg = nt.nodes.new("ShaderNodeBackground")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    env.image = bpy.data.images.load(path, check_existing=True)
    mp.inputs["Rotation"].default_value[2] = math.radians(rot_deg)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return w


def _apply_look(sc, look, cam, target, fill, sky=None):
    """Light for look; returns what to undo."""
    lights = [o for o in sc.objects if o.type == "LIGHT"]
    undo = {"world": sc.world, "lights": {o.name: o.hide_render for o in lights}, "added": []}
    if look == "as_built" and sc.world is None and not lights:
        look = "daylight"
    if fill is None:
        fill = look in ("daylight", "evening")
    suns = [o for o in lights if o.data.type == "SUN"]
    lamps = [o for o in lights if o.data.type != "SUN"]
    if look == "daylight":
        sc.world = _world("HP Daylight sky", (0.62, 0.74, 0.95), 2.5)
        for o in lights:
            o.hide_render = True
        s = bpy.data.objects.new("HP Daylight sun", bpy.data.lights.new("HP Daylight sun", "SUN"))
        sc.collection.objects.link(s)
        s.data.energy = 4.0
        s.data.angle = math.radians(3)
        s.rotation_euler = (math.radians(45), 0, math.radians(200))
        undo["added"].append(s)
    elif look == "hdri":
        az0, el0 = _sun_in_image(sky["path"])
        want = az0 if sky["azimuth"] is None else sky["azimuth"]
        sc.world = _hdri_world(sky["path"], az0 - want, sky["strength"])
        for o in suns:                      # the sky brings its own sun
            o.hide_render = True
        if sky["energy"] and sky["energy"] > 0:
            el = el0 if sky["elevation"] is None else sky["elevation"]
            s = bpy.data.objects.new("HP Sky sun", bpy.data.lights.new("HP Sky sun", "SUN"))
            sc.collection.objects.link(s)
            s.data.energy = sky["energy"]
            s.data.angle = math.radians(1.5)
            s.data.color = (1.0, 0.96, 0.9)
            s.rotation_euler = _direction(want, el).to_track_quat("Z", "Y").to_euler()
            undo["added"].append(s)
    elif look == "evening":
        sc.world = _world("HP Evening sky", (0.32, 0.38, 0.62), 0.12)
        for o in suns:
            o.hide_render = True
        for o in lamps:
            o.hide_render = False
        if not lamps:   # a warm ceiling light above what is looked at
            a = bpy.data.objects.new("HP Evening lamp", bpy.data.lights.new("HP Evening lamp", "AREA"))
            sc.collection.objects.link(a)
            a.data.shape = "DISK"
            a.data.size = 0.6
            a.data.energy = 250
            a.data.color = (1.0, 0.78, 0.55)
            a.location = (target.x, target.y, 2.3)
            undo["added"].append(a)
    if fill:
        energy, color = {"daylight": (450.0, (1.0, 0.97, 0.92)), "evening": (160.0, (1.0, 0.76, 0.52))}.get(
            look, (250.0, (1.0, 0.88, 0.74)))
        undo["added"].append(_fill_light(sc, cam, target, energy, color))
    return undo


def _undo_look(sc, undo):
    sc.world = undo["world"]
    for n, h in undo["lights"].items():
        o = bpy.data.objects.get(n)
        if o is not None:
            o.hide_render = h
    for o in undo["added"]:
        data = o.data
        bpy.data.objects.remove(o)
        bpy.data.lights.remove(data)


def _mean_luminance(path):
    import numpy as np
    img = bpy.data.images.load(path)
    try:
        a = np.array(img.pixels[:], dtype=np.float32).reshape(-1, 4)[:, :3]
    finally:
        bpy.data.images.remove(img)
    lum = a @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    return float(np.median(lum)), float(np.percentile(lum, 97))


def _render(sc, path, fmt, quality):
    sc.render.image_settings.file_format = fmt
    if fmt == "JPEG":
        sc.render.image_settings.quality = quality
    sc.render.image_settings.color_mode = "RGB"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def measure_exposure(sc, out_dir, mid=0.32):
    """A small, quick test render from the scene camera at exposure 0. Returns the EV that puts
    the median at the mid tone `mid` (display values) and keeps the brightest 3 % from burning
    out. Leaves the render settings as they were, except the Cycles quality."""
    r = sc.render
    keep = (r.resolution_percentage, r.filepath, r.image_settings.file_format,
            r.image_settings.color_mode, sc.view_settings.exposure)
    test = os.path.join(out_dir, "_exposure_test_%d.png" % os.getpid())
    try:
        _quality(sc, 48, True)
        sc.view_settings.exposure = 0.0
        r.resolution_percentage = 25
        _render(sc, test, "PNG", 90)
        med, hi = _mean_luminance(test)
    finally:
        if os.path.exists(test):
            os.remove(test)
        (r.resolution_percentage, r.filepath, r.image_settings.file_format,
         r.image_settings.color_mode, sc.view_settings.exposure) = keep
    ev = math.log2(mid / max(med, 1e-4)) if med > 0 else 0.0
    if hi > 0:
        ev = min(ev, math.log2(0.97 / hi) + 1.0)
    return round(max(-4.0, min(4.0, ev)), 2), {"median": round(med, 3), "p97": round(hi, 3)}


def _safe(s):
    return "".join(ch if ch.isalnum() or ch in " -_.,()" else "-" for ch in s).strip()


# --- render ---------------------------------------------------------------------------------------

def _owner(o):
    """The top object of o's parent chain: the sofa, not its cushion."""
    while o.parent is not None:
        o = o.parent
    return o


def _hide_for_render(names):
    """Hide objects (with their children) and collections from the render; returns what to undo.
    Lamps under a hidden object stay on: hiding a lamp shade keeps its light in the room."""
    undo = []
    for n in names or []:
        o = bpy.data.objects.get(n)
        c = bpy.data.collections.get(n)
        if o is None and c is None:
            raise HPError("Nothing called '%s' to hide" % n)
        if c is not None:
            undo.append((c, c.hide_render))
            c.hide_render = True
        if o is not None:
            for x in [o] + [k for k in o.children_recursive if k.type != "LIGHT"]:
                undo.append((x, x.hide_render))
                x.hide_render = True
    return undo


def _unhide(undo):
    for thing, h in reversed(undo):
        thing.hide_render = h


def check_view(camera, look_at, hide=None, options=None, points=400):
    """What stands between camera and look_at (objects, collections or selectors), before any
    render. Rays go from the camera to points spread over what should show; each ray that first
    hits something else counts for that thing (by its top object: the sofa, not a cushion).
    hide: things that will be hidden in the render (render_views hide=...), so they do not block.
    Returns the share visible, the share outside the frame, the blockers, and what to hide."""
    import random
    from bpy_extras.object_utils import world_to_camera_view
    cam = util.obj(camera)
    if cam.type != "CAMERA":
        raise HPError("'%s' is not a camera" % camera)
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    targets = set()
    for kind, x in _objects(look_at):
        objs = x if kind == "objects" else _selector_objects(x)
        targets |= {o.name for o in objs}
    hidden = set()
    for n in hide or []:
        o = bpy.data.objects.get(n)
        c = bpy.data.collections.get(n)
        if o is None and c is None:
            raise HPError("Nothing called '%s' to hide" % n)
        hidden |= {x.name for x in ([o] + list(o.children_recursive))} if o else set()
        hidden |= {x.name for x in c.all_objects} if c else set()
    # points spread through the bounds of each visible part of what should show
    rng = random.Random(1)
    boxes = []
    for kind, x in _objects(look_at):
        if kind == "objects":
            objs = x
        else:
            objs = [o for o in _selector_objects(x) if not o.hide_render]
        for o in objs:
            if o.type != "MESH" or o.hide_render:
                continue
            ev = o.evaluated_get(dg)
            ps = [ev.matrix_world @ Vector(c) for c in ev.bound_box]
            boxes.append(([min(p[i] for p in ps) for i in range(3)], [max(p[i] for p in ps) for i in range(3)]))
    if not boxes:
        raise HPError("Nothing visible to check in %s" % ", ".join(look_at))
    eye = cam.matrix_world.translation
    seen = outside = 0
    blockers = {}
    for k in range(points):
        lo, hi = boxes[k % len(boxes)]
        p = Vector([lo[i] + (hi[i] - lo[i]) * rng.random() for i in range(3)])
        v = world_to_camera_view(sc, cam, p)
        if v.z <= 0 or not (0 <= v.x <= 1 and 0 <= v.y <= 1):
            outside += 1
            continue
        origin, d = eye.copy(), (p - eye)
        dist = d.length
        d.normalize()
        verdict = "seen"
        for _ in range(16):
            hit, loc, _n, _i, obj, _m = sc.ray_cast(dg, origin, d, distance=dist - (origin - eye).length + 0.05)
            if not hit:
                break
            o = obj.original
            if o.name in targets:
                break
            if o.name in hidden or o.hide_render or o.type != "MESH":
                origin = loc + d * 0.002
                continue
            verdict = _owner(o).name
            break
        if verdict == "seen":
            seen += 1
        else:
            blockers[verdict] = blockers.get(verdict, 0) + 1
    n = float(points)
    found = sorted(({"object": b, "share": round(c / n, 2)} for b, c in blockers.items()), key=lambda b: -b["share"])
    return util.report(visible=round(seen / n, 2), outside_frame=round(outside / n, 2), blockers=found,
                       hide_suggestion=[b["object"] for b in found if b["share"] >= 0.03])


def render_views(camera, out_dir, selector=None, options=None, size_px=(1080, 1350), look="as_built",
                 samples=256, exposure=None, quality=92, sheet=True, fill=None, hide=None,
                 hdri=None, hdri_strength=2.0, sun_azimuth_deg=None, sun_elevation_deg=None, sun_energy=0.0):
    """Render finished pictures from camera into out_dir as JPG.

    selector: render one picture per option ('Selector · Pictures'); options: only these
    (indices or labels). Without a selector, one picture of what is shown now.
    look: 'as_built' (the file's own lights), 'daylight' (sky and sun, lamps off), 'evening'
    (dim sky, lamps on) or 'hdri' (a real sky from an HDR image lights the house through the
    windows; lamps stay on). fill: a soft light behind the camera that lights what it looks at,
    like a photographer's softbox (default: on for daylight and evening, off otherwise). It
    flattens the picture, so leave it off when the light is good.
    hdri: the .hdr file (tools/fetch_polyhaven.py fetches them); hdri_strength scales it.
    sun_azimuth_deg: turn the sky so its sun stands there (0 = +x, 90 = +y), e.g. towards the
    windows; sun_elevation_deg and sun_energy > 0 add a sun lamp from that side as well, for
    crisp sun patches (lower than the sky's own sun if a roof shades the windows).
    exposure: fixed EV; default: measured on a small test render.
    sheet=True also makes 'overview.jpg' with every option, in order.
    hide: objects or collections left out of these pictures only (a sofa or a ceiling lamp in
    the way, as a photographer moves them); check_view says what is in the way.
    The file's own settings, lights, choices and visibility are put back afterwards."""
    if look not in LOOKS:
        raise HPError("look is one of %s" % ", ".join(LOOKS))
    sky = None
    if look == "hdri":
        if not hdri or not os.path.isfile(hdri):
            raise HPError("look='hdri' needs hdri=<an .hdr file> (tools/fetch_polyhaven.py fetches one)")
        sky = dict(path=hdri, strength=hdri_strength, azimuth=sun_azimuth_deg,
                   elevation=sun_elevation_deg, energy=sun_energy)
    cam = util.obj(camera)
    if cam.type != "CAMERA":
        raise HPError("'%s' is not a camera" % camera)
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    r = sc.render
    target = cam.matrix_world.translation + cam.matrix_world.to_3x3() @ Vector((0, 0, -3))
    e, prop, keep, todo = None, None, None, [(None, "")]
    if selector:
        e = variants._find(selector)
        prop = variants._prop_of(e)
        keep = e[prop]
        items = variants._items(e, prop)
        if options:
            items = [(i, l) for i, l in items if _wanted(i, l, options)]
            if not items:
                raise HPError("None of %s is an option of %s" % (options, e.name))
        todo = items
    saved = dict(engine=r.engine, camera=sc.camera, x=r.resolution_x, y=r.resolution_y, pct=r.resolution_percentage,
                 path=r.filepath, fmt=r.image_settings.file_format, mode=r.image_settings.color_mode,
                 view=sc.view_settings.view_transform, look_=sc.view_settings.look,
                 ev=sc.view_settings.exposure, film=r.film_transparent)
    cy = sc.cycles
    cy_saved = {k: getattr(cy, k) for k in ("samples", "use_adaptive_sampling", "adaptive_threshold", "use_denoising",
                                             "max_bounces", "diffuse_bounces", "glossy_bounces",
                                             "transmission_bounces", "transparent_max_bounces",
                                             "sample_clamp_indirect", "caustics_reflective",
                                             "caustics_refractive", "device")}
    undo = None
    hidden = []
    files = []
    measured = None
    try:
        sc.camera = cam
        r.resolution_x, r.resolution_y = int(size_px[0]), int(size_px[1])
        r.resolution_percentage = 100
        r.film_transparent = False
        undo = _apply_look(sc, look, cam, target, fill, sky)
        hidden = _hide_for_render(hide)
        if exposure is None:
            if e is not None:
                variants.set_variant(e.name, todo[0][0])
            # evenings may stay darker
            exposure, measured = measure_exposure(sc, out_dir, {"daylight": 0.42, "evening": 0.24}.get(look, 0.32))
        _quality(sc, samples, False)
        sc.view_settings.exposure = exposure
        for i, label in todo:
            if e is not None:
                variants.set_variant(e.name, i)
                name = "%02d %s.jpg" % (i, _safe(label.split(" · ", 1)[-1] if " · " in label else label))
            else:
                name = _safe(cam.name.split(" · ", 1)[-1]) + ".jpg"
            path = os.path.join(out_dir, name)
            _render(sc, path, "JPEG", quality)
            files.append(path)
    finally:
        if e is not None:
            variants.set_variant(e.name, keep)
        _unhide(hidden)
        if undo is not None:
            _undo_look(sc, undo)
        r.engine, sc.camera = saved["engine"], saved["camera"]
        r.resolution_x, r.resolution_y, r.resolution_percentage = saved["x"], saved["y"], saved["pct"]
        r.filepath, r.film_transparent = saved["path"], saved["film"]
        r.image_settings.file_format, r.image_settings.color_mode = saved["fmt"], saved["mode"]
        sc.view_settings.view_transform = saved["view"]
        try:
            sc.view_settings.look = saved["look_"]
        except TypeError:
            pass
        sc.view_settings.exposure = saved["ev"]
        for k, v in cy_saved.items():
            try:
                setattr(cy, k, v)
            except (TypeError, AttributeError):
                pass
    out = {"files": files, "look": look, "exposure_ev": exposure, "size_px": list(size_px), "samples": samples}
    if hide:
        out["hidden"] = list(hide)
    if measured:
        out["exposure_measured"] = measured
    if sheet and len(files) > 1:
        out["overview"] = contact_sheet(files, os.path.join(out_dir, "overview.jpg"))
    return util.report(**out)


def contact_sheet(files, out_path, columns=None, width_px=2400, gap_px=16):
    """One picture with all the given pictures in a grid, in order (to compare options)."""
    import numpy as np
    n = len(files)
    columns = columns or min(n, 5 if n > 8 else 4 if n > 4 else n)
    rows = -(-n // columns)
    imgs = [bpy.data.images.load(f) for f in files]
    try:
        w0, h0 = imgs[0].size
        cw = (width_px - gap_px * (columns + 1)) // columns
        ch = int(round(cw * h0 / w0))
        H = rows * ch + gap_px * (rows + 1)
        W = columns * cw + gap_px * (columns + 1)
        sheet = np.ones((H, W, 4), dtype=np.float32)
        for k, img in enumerate(imgs):
            img.scale(cw, ch)
            a = np.array(img.pixels[:], dtype=np.float32).reshape(ch, cw, 4)
            row, col = divmod(k, columns)
            y0 = H - gap_px - (row + 1) * ch - row * gap_px        # pixel rows start at the bottom
            x0 = gap_px + col * (cw + gap_px)
            sheet[y0:y0 + ch, x0:x0 + cw, :3] = a[:, :, :3]
        out = bpy.data.images.new("hp sheet", W, H)
        out.pixels.foreach_set(sheet.ravel())
        out.filepath_raw = os.path.abspath(out_path)
        out.file_format = "JPEG"
        out.save()
        bpy.data.images.remove(out)
    finally:
        for img in imgs:
            bpy.data.images.remove(img)
    return os.path.abspath(out_path)
