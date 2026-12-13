# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the Home Planner tests inside Blender, headless:

    blender -b --factory-startup --python tests/run.py -- [-k pattern] [-v]

Exit code 0 when all tests pass.
"""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "addon"))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import home_planner  # noqa: E402

home_planner.register()

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
pattern = None
verbosity = 1
if "-k" in argv:
    pattern = argv[argv.index("-k") + 1]
if "-v" in argv:
    verbosity = 2

loader = unittest.TestLoader()
if pattern:
    loader.testNamePatterns = ["*%s*" % pattern]
suite = loader.discover(HERE, pattern="test_*.py", top_level_dir=HERE)
print("Blender %s, Python %s" % (bpy.app.version_string, sys.version.split()[0]))
result = unittest.TextTestRunner(verbosity=verbosity, stream=sys.stdout).run(suite)
sys.stdout.flush()
code = 0 if result.wasSuccessful() else 1
if not result.testsRun:
    print("No tests ran")
    code = 1
os._exit(code)
