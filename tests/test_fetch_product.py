# SPDX-License-Identifier: GPL-3.0-or-later
"""fetch_product.py without network: a fake opener answers like IKEA and a maker page."""
import io
import json
import os
import sys
import tempfile
import unittest

from helpers import ROOT

sys.path.insert(0, os.path.join(ROOT, "tools"))
import fetch_product as fp  # noqa: E402

ROTERA = {"productName": "DYVLINGE", "modelUrl": "https://web-api.ikea.com/se/sv/rotera/static/models/00581918-mini.glb",
          "measurements": [{"measurementType": "width", "value": 63}, {"measurementType": "depth", "value": 75},
                           {"measurementType": "height", "value": 68}], "productId": "00581918"}
PAGE = '<html><script>{"model":"https:\\/\\/cdn.maker.example\\/m\\/chair_v2.glb?x=1"}</script>' \
       '<a href="https://cdn.maker.example/m/chair.usdz">AR</a></html>'


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener(req, timeout=None):
    u = req.full_url
    if "rotera/data/model" in u:
        return _Resp(json.dumps(ROTERA).encode())
    if u.endswith(".glb") or ".glb?" in u or u.endswith(".usdz"):
        return _Resp(b"glTF fake model bytes")
    if "maker.example/product" in u:
        return _Resp(PAGE.encode())
    raise OSError("unexpected url %s" % u)


class FetchTest(unittest.TestCase):
    def test_article(self):
        self.assertEqual(fp.ikea_article("https://www.ikea.com/se/sv/p/dyvlinge-snurrfatoelj-kelinge-orange-00581918/"),
                         "00581918")
        self.assertEqual(fp.ikea_article("s69430111"), "69430111")

    def test_ikea(self):
        d = tempfile.mkdtemp()
        r = fp.fetch_ikea("00581918", dest=d, opener=opener)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["measurements_cm"], {"width": 63, "depth": 75, "height": 68})
        self.assertTrue(os.path.isfile(r["model_path"]))
        self.assertTrue(os.path.isfile(os.path.splitext(r["model_path"])[0] + ".json"))

    def test_ikea_falls_back_to_the_product_page(self):
        page = '<script>{"x":"https:\\/\\/web-api.ikea.com\\/dimma\\/assets\\/00581918\\/simple.glb?cn=pip"}</script>'

        def op(req, timeout=None):
            u = req.full_url
            if "rotera/data/model" in u:
                raise OSError("HTTP Error 401: Unauthorized")
            if "/p/" in u:
                return _Resp(page.encode())
            if ".glb" in u:
                return _Resp(b"glTF model")
            raise OSError(u)
        r = fp.fetch_ikea("https://www.ikea.com/se/sv/p/dyvlinge-00581918/", dest=tempfile.mkdtemp(), opener=op)
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["model_path"].endswith("ikea_00581918.glb"))
        self.assertTrue(os.path.isabs(r["model_path"]))
        self.assertEqual(r["measurements_cm"], {})
        self.assertIn("product page", r["note"])

    def test_page(self):
        r = fp.fetch_page("https://maker.example/product/1", opener=opener)
        self.assertEqual(len(r["models"]), 2)
        self.assertTrue(r["models"][0]["url"].startswith("https://cdn.maker.example/m/chair_v2.glb"))
        r = fp.fetch_page("https://maker.example/product/1", pick=1, dest=tempfile.mkdtemp(), opener=opener)
        self.assertTrue(r["model_path"].endswith(".usdz"))
