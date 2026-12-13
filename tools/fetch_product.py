# SPDX-License-Identifier: GPL-3.0-or-later
"""Find and download a product's 3D model from the maker, for your own use on this computer.

Models stay on your computer (default: Documents\\Home Planner\\models). Never put them in the
repository: makers allow personal use only.

    python tools/fetch_product.py ikea https://www.ikea.com/se/sv/p/dyvlinge-snurrfatoelj-kelinge-orange-00581918/
    python tools/fetch_product.py ikea 00581918 --country se --language sv
    python tools/fetch_product.py page https://maker.example/product/123        # list model links on a page
    python tools/fetch_product.py page https://maker.example/product/123 --pick 1

Prints JSON: model file, the product page's measurements and where they came from.
Standard library only, so any Python 3.9+ works (also Blender's own Python).
"""

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) HomePlanner/0.1"
MODEL_RE = re.compile(r"https?://[^\s\"'<>\\]+?\.(?:glb|gltf|usdz)(?:\?[^\s\"'<>\\]*)?", re.I)


def default_dest():
    return os.path.join(os.path.expanduser("~"), "Documents", "Home Planner", "models")


def _get(url, opener=None, accept="*/*", referer=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept,
                                               **({"Referer": referer} if referer else {})})
    with (opener or urllib.request.urlopen)(req, timeout=60) as r:
        return r.read()


def ikea_article(text):
    found = re.findall(r"(?<!\d)(\d{8})(?!\d)", text)
    if not found:
        raise SystemExit("No 8-digit IKEA article number in '%s'" % text)
    return found[-1]


def ikea_measurements(data):
    """Turn rotera 'measurements' into width/depth/height in cm where they are stated."""
    out = {}
    names = {"width": "width", "depth": "depth", "height": "height", "length": "length",
             "diameter": "diameter", "seat height": "seat_height"}
    for m in data.get("measurements", []):
        t = str(m.get("measurementType", "")).lower()
        if t in names:
            out[names[t]] = m.get("value")
    return out


def fetch_ikea(product, country="se", language="sv", dest=None, opener=None):
    """IKEA: first the 3D data service (gives measurements too), then the model link that the
    public product page itself contains. The data service often answers 401 outside the page."""
    art = ikea_article(product)
    meta_url = "https://web-api.ikea.com/%s/%s/rotera/data/model/%s/" % (country, language, art)
    data, problem = {}, None
    try:
        data = json.loads(_get(meta_url, opener, "application/json"))
    except Exception as e:
        problem = "3D data service: %s" % e
    url = data.get("modelUrl")
    source = meta_url
    if not url:
        page = product if product.startswith("http") else "https://www.ikea.com/%s/%s/p/-%s/" % (country, language, art)
        try:
            links = list_page_models(page, opener)
        except Exception as e:
            links = []
            problem = (problem + "; " if problem else "") + "product page: %s" % e
        links = sorted(links, key=lambda u: (art not in u, not u.split("?")[0].endswith(".glb")))
        if not links:
            return {"ok": False, "article": art, "error": problem or "IKEA has no 3D model for this article",
                    "measurements_cm": ikea_measurements(data),
                    "use": "place_product without model_path (size box)"}
        url, source = links[0], page
    res = _download(url, dest, "ikea_%s" % art, opener)
    meas = ikea_measurements(data)
    res.update(article=art, product_name=data.get("productName"), model_source=source, measurements_cm=meas,
               note=("Check width/depth/height against the product page before placing." if meas else
                     "Read width, depth and height from the product page and pass them as size_cm."))
    _write_meta(res, data)
    return res


def list_page_models(url, opener=None):
    html = _get(url, opener, "text/html").decode("utf8", "replace")
    links = []
    for m in MODEL_RE.findall(html.replace("\\/", "/")):
        if m not in links:
            links.append(m)
    return links


def fetch_page(url, pick=None, dest=None, opener=None):
    links = list_page_models(url, opener)
    if not links:
        return {"ok": False, "page": url, "error": "No .glb/.gltf/.usdz links on the page",
                "hint": "The maker may only show the model in a viewer. Use a size box instead."}
    if pick is None:
        return {"ok": True, "page": url, "models": [{"index": i, "url": u} for i, u in enumerate(links)],
                "next": "run again with --pick <index>"}
    u = links[pick]
    slug = re.sub(r"[^a-z0-9]+", "_", url.lower().split("//")[-1])[:60].strip("_")
    res = _download(u, dest, slug, opener, referer=url)
    res.update(page=url)
    _write_meta(res, {})
    return res


def _download(url, dest, stem, opener=None, referer=None):
    dest = os.path.abspath(dest or default_dest())
    os.makedirs(dest, exist_ok=True)
    ext = os.path.splitext(url.split("?")[0])[1].lower() or ".glb"
    path = os.path.join(dest, stem + ext)
    data = _get(url, opener, referer=referer)
    with open(path, "wb") as f:
        f.write(data)
    return {"ok": True, "model_path": path, "model_url": url, "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def _write_meta(res, raw):
    with open(os.path.splitext(res["model_path"])[0] + ".json", "w", encoding="utf8") as f:
        json.dump({"result": res, "source_data": raw}, f, ensure_ascii=False, indent=1)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["ikea", "page"])
    ap.add_argument("product", help="IKEA product URL or article number, or a product page URL")
    ap.add_argument("--country", default="se")
    ap.add_argument("--language", default="sv")
    ap.add_argument("--pick", type=int)
    ap.add_argument("--dest", default=None, help="folder for models (default %s)" % default_dest())
    a = ap.parse_args(argv)
    if a.kind == "ikea":
        res = fetch_ikea(a.product, a.country, a.language, a.dest)
    else:
        res = fetch_page(a.product, a.pick, a.dest)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
