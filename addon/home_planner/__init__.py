# SPDX-License-Identifier: GPL-3.0-or-later
"""Home Planner: plan a home in Blender together with an AI.

For the AI through Blender MCP (the add-on is installed in the 'user_default' repository):

    import bl_ext.user_default.home_planner.api as hp
"""

if "bpy" in locals():
    import importlib
    for _m in ("naming", "geom", "util", "gn", "parts", "adopt", "walls", "doors", "windows", "trims", "kitchens", "wardrobes", "finishes", "photomodel", "shots", "sky", "focus", "leaves", "mcpport", "floorplan", "products", "furniture", "cameras",
               "variants", "surfaces", "groups", "measure", "api", "ops", "ui"):
        if _m in locals():
            importlib.reload(locals()[_m])

import bpy  # noqa: E402

from . import naming, geom, util, gn, parts, adopt, walls, doors, windows, trims, kitchens, wardrobes, finishes, sky, floorplan, products, furniture, cameras, focus, leaves  # noqa: E402,F401
from . import variants, surfaces, groups, measure, mcpport, api, ops, ui  # noqa: E402,F401

_classes = measure.classes + ops.classes + ui.classes


@bpy.app.handlers.persistent
def _upgrade_on_load(_dummy=None):
    """A house saved with an older Home Planner gets the newer node groups (values kept)."""
    try:
        doors.upgrade()
    except Exception as e:  # never stop a file from opening
        print("Home Planner: could not upgrade the door group:", e)
    try:
        ops.sync_sky_props(bpy.context.scene)
    except Exception as e:
        print("Home Planner: could not read the sky:", e)


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    ops.register_props()
    leaves.register_props()
    furniture.register()
    mcpport.register()
    if _upgrade_on_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_upgrade_on_load)


def unregister():
    if _upgrade_on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_upgrade_on_load)
    mcpport.unregister()
    furniture.unregister()
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)
    ops.unregister_props()
    leaves.unregister_props()
