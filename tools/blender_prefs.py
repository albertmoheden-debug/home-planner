# SPDX-License-Identifier: GPL-3.0-or-later
"""Run by setup.ps1 inside Blender, in two sessions:

    blender -b --python tools/blender_prefs.py -- repo
    blender -b --python tools/blender_prefs.py -- addons <port>

'repo' switches on Blender's lab.blender.org repository and saves the preferences (a
repository takes effect in the next session). 'addons' enables the MCP add-on installed
there and Home Planner, sets the MCP port and auto start, and saves. Prints 'HP_OK ...'.
"""
import sys

import addon_utils
import bpy

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
phase = args[0] if args else "addons"
prefs = bpy.context.preferences

if phase == "repo":
    repo = next((r for r in prefs.extensions.repos if r.module == "lab_blender_org"), None)
    if repo is None:     # Blender's default entry, lost when preferences were saved from the command line
        repo = prefs.extensions.repos.new(name="lab.blender.org", module="lab_blender_org",
                                          remote_url="https://lab.blender.org/")
    repo.enabled = True
    bpy.ops.wm.save_userpref()
    print("HP_OK repo", repo.name)
    sys.exit(0)

port = int(args[1]) if len(args) > 1 else 9877
enabled = None
for mod in ("bl_ext.lab_blender_org.mcp", "bl_ext.user_default.mcp"):
    if mod not in prefs.addons:
        try:
            addon_utils.enable(mod, default_set=True, handle_error=None)
        except Exception:
            continue
    if mod in prefs.addons:
        enabled = mod
        break
if enabled is None:
    print("HP_FAIL the MCP add-on is not installed")
    sys.exit(1)

p = prefs.addons[enabled].preferences
p.port = port
p.use_autostart = True
# A new Blender profile has online access off, and the MCP add-on will not start without it.
prefs.system.use_online_access = True

hp = "bl_ext.user_default.home_planner"
if hp not in prefs.addons:
    addon_utils.enable(hp, default_set=True, handle_error=None)
bpy.ops.wm.save_userpref()
print("HP_OK", enabled, "port", p.port, "autostart", p.use_autostart, "online_access",
      prefs.system.use_online_access, "home_planner", hp in prefs.addons)
