# SPDX-License-Identifier: GPL-3.0-or-later
"""fetch_polyhaven.py without network: a fake opener answers like the Poly Haven API."""
import io
import json
import os
import sys
import tempfile
import unittest

from helpers import ROOT

sys.path.insert(0, os.path.join(ROOT, "tools"))
import fetch_polyhaven as ph  # noqa: E402

ASSETS = {"sky_a": {"name": "Sky A", "download_count": 10, "tags": ["clear"], "categories": ["skies"]},
          "sky_b": {"name": "Sky B", "download_count": 99, "tags": ["overcast"], "categories": ["skies"]}}
FILES = {"hdri": {"2k": {"hdr": {"url": "https://dl.polyhaven.org/sky_b_2k.hdr", "size": 5}}},
         "nor_gl": {"2k": {"jpg": {"url": "https://dl.polyhaven.org/wall_nor_gl_2k.jpg"}}},
         "Rough": {"2k": {"jpg": {"url": "https://dl.polyhaven.org/wall_rough_2k.jpg"}}}}


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener(req, timeout=None):
    u = req.full_url
    if "/assets?" in u:
        return _Resp(json.dumps(ASSETS).encode())
    if "/files/" in u:
        return _Resp(json.dumps(FILES).encode())
    if u.startswith("https://dl.polyhaven.org/"):
        return _Resp(b"bytes")
    raise OSError("unexpected url %s" % u)


class PolyHavenTest(unittest.TestCase):
    def test_search(self):
        r = ph.search("skies", opener=opener)
        self.assertEqual([a["id"] for a in r["assets"]], ["sky_b", "sky_a"])
        self.assertEqual([a["id"] for a in ph.search("skies", tag="clear", opener=opener)["assets"]], ["sky_a"])
        with self.assertRaises(ValueError):
            ph.search("models", opener=opener)

    def test_downloads(self):
        d = tempfile.mkdtemp()
        r = ph.fetch_hdri("sky_b", dest=d, opener=opener)
        self.assertEqual(os.path.basename(r["path"]), "sky_b_2k.hdr")
        self.assertTrue(os.path.isfile(r["path"]))
        t = ph.fetch_texture("wall", maps=("nor_gl", "rough"), dest=d, opener=opener)
        self.assertEqual(sorted(os.path.basename(p) for p in t["maps"].values()),
                         ["wall_nor_gl_2k.jpg", "wall_rough_2k.jpg"])
        with self.assertRaises(ValueError):
            ph.fetch_hdri("sky_b", res="8k", dest=d, opener=opener)
        with self.assertRaises(ValueError):
            ph.fetch_texture("wall", maps=("diff",), dest=d, opener=opener)
