# SPDX-License-Identifier: GPL-3.0-or-later
"""Pictures from photos: straighten a photographed picture and give it its real size.

Corner order everywhere: top-left, top-right, bottom-right, bottom-left, as seen in the
photo, in pixels from the photo's top-left corner (y downwards).

The real size comes from one of:
- an A4 sheet lying flat on the picture or the wall next to it (its four corners),
- a folding ruler / tape measure along the picture: two points on it and the length between
  them (the shape is then worked out from the perspective, as Zhang & He's whiteboard method),
- or the size measured directly (frame_cm).
"""

import math
import os

import numpy as np

A4_CM = (21.0, 29.7)


# --- pure maths (numpy only) ---------------------------------------------------------

def homography(src, dst):
    """3x3 matrix H with dst ~ H @ src for four point pairs."""
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        A.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    _, _, vt = np.linalg.svd(np.asarray(A, dtype=np.float64))
    H = vt[-1].reshape(3, 3)
    return H / H[2, 2]


def apply_h(H, pts):
    p = np.c_[np.asarray(pts, dtype=np.float64), np.ones(len(pts))] @ H.T
    return p[:, :2] / p[:, 2:3]


def rect_aspect(corners_px, principal_px):
    """Width/height of the real rectangle seen at corners_px (TL, TR, BR, BL).

    Assumes square pixels and the principal point at principal_px (the photo centre).
    Returns (aspect, focal_px or None).
    """
    tl, tr, br, bl = [np.array([c[0], c[1], 1.0]) for c in corners_px]
    m1, m2, m3, m4 = tl, tr, bl, br            # Zhang & He order: (0,0) (w,0) (0,h) (w,h)
    k2 = np.dot(np.cross(m1, m4), m3) / np.dot(np.cross(m2, m4), m3)
    k3 = np.dot(np.cross(m1, m4), m2) / np.dot(np.cross(m3, m4), m2)
    n2 = k2 * m2 - m1
    n3 = k3 * m3 - m1
    u0, v0 = principal_px
    den = n2[2] * n3[2]
    f = None
    if abs(den) > 1e-12:
        f2 = -((n2[0] * n3[0] - (n2[0] * n3[2] + n2[2] * n3[0]) * u0 + n2[2] * n3[2] * u0 * u0) +
               (n2[1] * n3[1] - (n2[1] * n3[2] + n2[2] * n3[1]) * v0 + n2[2] * n3[2] * v0 * v0)) / den
        if f2 > 0:
            f = math.sqrt(f2)
    if f is None:
        return math.sqrt((n2[0] ** 2 + n2[1] ** 2) / (n3[0] ** 2 + n3[1] ** 2)), None
    Ai = np.linalg.inv(np.array([[f, 0, u0], [0, f, v0], [0, 0, 1.0]]))
    B = Ai.T @ Ai
    return math.sqrt((n2 @ B @ n2) / (n3 @ B @ n3)), f


def frame_size_from_a4(frame_px, a4_px, a4_cm=A4_CM, a4_landscape=False):
    """Frame size in cm from an A4 sheet in the same plane."""
    w, h = (a4_cm[1], a4_cm[0]) if a4_landscape else a4_cm
    H = homography(a4_px, [(0, 0), (w, 0), (w, h), (0, h)])
    q = apply_h(H, frame_px)
    fw = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
    fh = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2
    return float(fw), float(fh)


def frame_size_from_ruler(frame_px, ruler_px, ruler_cm, principal_px):
    """Frame size in cm from two points on a ruler lying in the picture's plane."""
    aspect, f = rect_aspect(frame_px, principal_px)
    H = homography(frame_px, [(0, 0), (aspect, 0), (aspect, 1), (0, 1)])
    r = apply_h(H, ruler_px)
    d = float(np.linalg.norm(r[1] - r[0]))
    if d < 1e-9:
        raise ValueError("the two ruler points are the same")
    scale = ruler_cm / d
    return aspect * scale, scale, f


def warp(photo, frame_px, out_w, out_h):
    """Straighten the frame region of photo (H x W x C float array, top row first)."""
    H = homography([(0, 0), (out_w, 0), (out_w, out_h), (0, out_h)], frame_px)
    ys, xs = np.mgrid[0:out_h, 0:out_w]
    pts = np.c_[xs.ravel() + 0.5, ys.ravel() + 0.5]
    src = apply_h(H, pts) - 0.5
    sh, sw = photo.shape[:2]
    x = np.clip(src[:, 0], 0, sw - 1.001)
    y = np.clip(src[:, 1], 0, sh - 1.001)
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    fx = (x - x0)[:, None]
    fy = (y - y0)[:, None]
    p = photo
    out = (p[y0, x0] * (1 - fx) * (1 - fy) + p[y0, x0 + 1] * fx * (1 - fy) +
           p[y0 + 1, x0] * (1 - fx) * fy + p[y0 + 1, x0 + 1] * fx * fy)
    return out.reshape(out_h, out_w, -1)


# --- Blender side ------------------------------------------------------------------

def _load_array(path):
    import bpy
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[::-1].copy()


def _save_array(arr, path):
    import bpy
    h, w = arr.shape[:2]
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(arr[::-1]).ravel().astype(np.float32))
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def straighten_photo(photo_path, frame_px, a4_px=None, a4_landscape=False, ruler_px=None, ruler_cm=None,
                     frame_cm=None, out_path=None, px_per_cm=20):
    """Straighten a flat thing in a photo (a picture, a piece of wallpaper, a tile) and measure it.

    frame_px: its four corners in the photo (TL, TR, BR, BL), in pixels. The scale comes from
    a4_px (an A4 sheet in the same plane), ruler_px plus ruler_cm (two points on a folding
    rule), or frame_cm (width, height) if measured. Returns the straightened image (saved as
    '<photo> - straight.png' unless out_path is given) and the size in cm.
    """
    from .util import HPError
    path = os.path.abspath(photo_path)
    if not os.path.isfile(path):
        raise HPError("Photo not found: %s" % path)
    if len(frame_px) != 4:
        raise HPError("frame_px needs four corners: top-left, top-right, bottom-right, bottom-left")
    photo = _load_array(path)
    ph, pw = photo.shape[:2]
    method = None
    focal = None
    if frame_cm:
        w_cm, h_cm = frame_cm
        method = "measured"
    elif a4_px:
        w_cm, h_cm = frame_size_from_a4(frame_px, a4_px, a4_landscape=a4_landscape)
        method = "A4 sheet"
    elif ruler_px and ruler_cm:
        try:
            w_cm, h_cm, focal = frame_size_from_ruler(frame_px, ruler_px, ruler_cm, (pw / 2.0, ph / 2.0))
        except ValueError as e:
            raise HPError(str(e)) from None
        method = "ruler and perspective"
    else:
        raise HPError("Give a4_px, ruler_px with ruler_cm, or frame_cm")
    k = min(px_per_cm, 3000.0 / max(w_cm, h_cm))
    out_w, out_h = max(8, int(round(w_cm * k))), max(8, int(round(h_cm * k)))
    straight = warp(photo, frame_px, out_w, out_h)
    out = out_path or os.path.splitext(path)[0] + " - straight.png"
    _save_array(straight, out)
    return {"ok": True, "image": out, "size_cm": [round(w_cm, 1), round(h_cm, 1)], "method": method,
            "photo": path, "focal_px": round(focal, 1) if focal else None, "_size": (w_cm, h_cm)}


def picture_from_photo(photo_path, frame_px, name, room=None, a4_px=None, a4_landscape=False,
                       ruler_px=None, ruler_cm=None, frame_cm=None, out_path=None, px_per_cm=20,
                       location_cm=None, rotation_deg=0.0):
    """Straighten a photographed picture and create it in its real size.

    frame_px: the picture's four outer corners in the photo (TL, TR, BR, BL), in pixels.
    Give the scale with a4_px (four corners of an A4 sheet), or ruler_px (two points on a
    ruler) plus ruler_cm (their distance), or frame_cm (width, height) if measured.
    The straightened image is saved next to the photo as '<photo> - straight.png'.
    """
    s = straighten_photo(photo_path, frame_px, a4_px=a4_px, a4_landscape=a4_landscape, ruler_px=ruler_px,
                         ruler_cm=ruler_cm, frame_cm=frame_cm, out_path=out_path, px_per_cm=px_per_cm)
    res = place_picture(name, s["image"], s["_size"], room=room, location_cm=location_cm, rotation_deg=rotation_deg)
    res.update(size_cm=s["size_cm"], method=s["method"], straightened_image=s["image"], focal_px=s["focal_px"])
    obj = __import__("bpy").data.objects[res["object"]]
    obj["hp_size_source"] = s["method"]
    obj["hp_photo"] = s["photo"]
    return res


def place_picture(name, image_path, size_cm, room=None, location_cm=None, rotation_deg=0.0, depth_cm=2.0):
    """Create a picture of size_cm (width, height) showing image_path on its front.

    The front faces -Y when rotation_deg is 0; the origin is the centre of the back, so
    location_cm on a wall face hangs it flat on the wall.
    """
    import bpy
    from . import naming as N
    from . import util
    w, h = util.cm(list(size_cm))
    d = depth_cm * util.CM
    oname = util.unique_object_name(N.item_name("Picture " + name if not name.lower().startswith("picture")
                                                else name, room))
    hw, hh = w / 2, h / 2
    v = [(-hw, 0, -hh), (hw, 0, -hh), (hw, 0, hh), (-hw, 0, hh),
         (-hw, -d, -hh), (hw, -d, -hh), (hw, -d, hh), (-hw, -d, hh)]
    f = [(4, 5, 6, 7), (1, 0, 3, 2), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(oname)
    me.from_pydata(v, [], f)
    uv = me.uv_layers.new()
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = ((co.x + hw) / w, (co.z + hh) / h) if poly.index == 0 else (0, 0)
        poly.material_index = 0 if poly.index == 0 else 1
    img = bpy.data.images.load(os.path.abspath(image_path), check_existing=True)
    mat = bpy.data.materials.new(N.join("MAT Picture", name))
    tex = None
    bsdf = util.principled(mat)
    if bsdf is not None:
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.location = (bsdf.location.x - 320, bsdf.location.y)
        mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.4
    me.materials.append(mat)
    me.materials.append(util.material("MAT Picture Edge", util.hex_color("#2b2724"), 0.5))
    me.update()
    o = bpy.data.objects.new(oname, me)
    util.group_collection("Pictures", room).objects.link(o)
    o[N.P_KIND] = "picture"
    o["hp_frame_cm"] = [round(float(size_cm[0]), 1), round(float(size_cm[1]), 1)]
    if room:
        o[N.P_ROOM] = room
    if location_cm:
        o.location = util.cm(list(location_cm))
    o.rotation_euler = (0, 0, math.radians(rotation_deg))
    return util.report(object=o.name, size_cm=list(o["hp_frame_cm"]), image=os.path.abspath(image_path))
