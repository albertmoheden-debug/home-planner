# SPDX-License-Identifier: GPL-3.0-or-later
"""Download free (CC0) skies and textures from Poly Haven (polyhaven.com) through its public API.

Files go to Documents\\Home Planner\\assets (or --dest). They are CC0, but keep them out of the
repository anyway: they are large, and every computer can fetch its own.

    python tools/fetch_polyhaven.py search skies --tag overcast        # list HDRIs (sky light)
    python tools/fetch_polyhaven.py search textures --tag plaster
    python tools/fetch_polyhaven.py hdri kloofendal_48d_partly_cloudy_puresky --res 2k
    python tools/fetch_polyhaven.py texture beige_wall_001 --maps nor_gl rough --res 2k

Prints JSON with the file paths. Then: render_views(look="hdri", hdri=<path>) for the sky, and
add_wall_texture(<material>, normal_map=..., roughness_map=...) for the walls.
Standard library only, so any Python 3.9+ works (also Blender's own Python).
"""

import argparse
import json
import os
import sys
import urllib.request

API = "https://api.polyhaven.com"
UA = "HomePlanner (polyhaven fetch)"


def default_dest():
    return os.path.join(os.path.expanduser("~"), "Documents", "Home Planner", "assets")


def _get(url, opener=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with (opener or urllib.request.urlopen)(req, timeout=120) as r:
        return r.read()


def _json(path, opener=None):
    return json.loads(_get(API + path, opener).decode("utf8"))


def search(kind, tag=None, category=None, limit=15, opener=None):
    """Assets of kind 'skies' (HDRIs) or 'textures', most downloaded first."""
    if kind not in ("skies", "hdris", "textures"):
        raise ValueError("kind is 'skies' or 'textures'")
    path = "/assets?type=" + ("textures" if kind == "textures" else "hdris")
    if category or kind == "skies":
        path += "&categories=" + (category or "skies")
    found = _json(path, opener)
    rows = []
    for key, a in found.items():
        words = [w.lower() for w in a.get("tags", []) + a.get("categories", [])]
        if tag and tag.lower() not in words:
            continue
        rows.append({"id": key, "name": a.get("name"), "downloads": a.get("download_count", 0),
                     "tags": a.get("tags", [])[:8], "categories": a.get("categories", [])})
    rows.sort(key=lambda r: -r["downloads"])
    return {"ok": True, "assets": rows[:limit], "license": "CC0"}


def _save(url, dest, opener=None):
    dest = os.path.abspath(dest or default_dest())
    os.makedirs(dest, exist_ok=True)
    path = os.path.join(dest, url.rsplit("/", 1)[-1])
    if not os.path.exists(path):
        data = _get(url, opener)
        with open(path, "wb") as f:
            f.write(data)
    return path


def fetch_hdri(asset, res="2k", dest=None, opener=None):
    files = _json("/files/" + asset, opener)
    try:
        f = files["hdri"][res]["hdr"]
    except KeyError:
        raise ValueError("No %s HDR of '%s' (try 1k, 2k, 4k)" % (res, asset))
    path = _save(f["url"], dest, opener)
    return {"ok": True, "asset": asset, "path": path, "bytes": f.get("size"), "license": "CC0",
            "source": "https://polyhaven.com/a/" + asset}


def fetch_texture(asset, maps=("nor_gl", "rough"), res="2k", dest=None, opener=None):
    files = _json("/files/" + asset, opener)
    keys = {k.lower(): k for k in files}
    out = {}
    for m in maps:
        k = keys.get(m.lower())
        if k is None:
            raise ValueError("'%s' has no map '%s' (it has %s)" % (asset, m, ", ".join(sorted(files))))
        variants = files[k].get(res) or {}
        f = variants.get("jpg") or variants.get("png")
        if f is None:
            raise ValueError("No %s %s map of '%s'" % (res, m, asset))
        out[m] = _save(f["url"], dest, opener)
    return {"ok": True, "asset": asset, "maps": out, "license": "CC0", "source": "https://polyhaven.com/a/" + asset}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["search", "hdri", "texture"])
    ap.add_argument("what", help="search: skies or textures; otherwise the asset id")
    ap.add_argument("--tag")
    ap.add_argument("--category")
    ap.add_argument("--res", default="2k")
    ap.add_argument("--maps", nargs="+", default=["nor_gl", "rough"])
    ap.add_argument("--dest", default=None, help="folder (default %s)" % default_dest())
    a = ap.parse_args(argv)
    try:
        if a.kind == "search":
            res = search(a.what, a.tag, a.category)
        elif a.kind == "hdri":
            res = fetch_hdri(a.what, a.res, a.dest)
        else:
            res = fetch_texture(a.what, a.maps, a.res, a.dest)
    except (ValueError, OSError) as e:
        res = {"ok": False, "error": str(e)}
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
