# SPDX-License-Identifier: GPL-3.0-or-later
"""Naming rules for Home Planner scenes. See docs/naming.md for the specification.

Pure Python: no bpy import, so the rules can be tested anywhere.
"""

SEP = " · "

# Top-level collections (playbook structure).
HOUSE = "House"
ROOMS = "Rooms"
WIP = "Work in Progress"
REFERENCES = "References"
CAMERAS = "Cameras and Lights"
TOP_LEVEL = (HOUSE, ROOMS, WIP, REFERENCES, CAMERAS)

# Group collections inside a room: "<Group> · <Room>".
GROUPS = ("Furniture", "Appliances", "Fixtures", "Lighting", "Decor", "Pictures", "Variants")
DEFAULT_GROUP = "Furniture"

ROOM_PREFIX = "Room"
FLOOR_PREFIX = "Floor"
WALL_PREFIX = "Walls"
CAMERA_PREFIX = "Camera"
SELECTOR_PREFIX = "Selector"
LABEL_PREFIX = "Label"
FLOORPLAN_PREFIX = "Floor Plan"
PHOTO_MODEL_PREFIX = "Photo Model"   # draft collection "Photo Model · <name>" in Work in Progress

# Custom property keys. Everything Home Planner stores on data-blocks starts with "hp_".
P_KIND = "hp_kind"                  # wall | floor | door | window | trim | cabinet | worktop | wardrobe | sliding_doors | product | picture | selector | camera | floorplan | photo_part
P_ROOM = "hp_room"
P_SIZE = "hp_size_cm"               # product page size (w, d, h)
P_MODEL_SIZE = "hp_model_size_cm"   # model bounding box after import (w, d, h)
P_DEVIATION = "hp_deviation_cm"     # model minus product page (w, d, h)
P_STATUS = "hp_status"              # model ok | model deviates | size box | model from photo
P_FLAGS = "hp_flags"                # human readable warnings, "; " separated
P_SOURCE = "hp_source_url"
P_MODEL = "hp_model_path"
P_MOVABLE = "hp_movable"
P_WALL = "hp_wall"                  # JSON wall definition
P_SURFACE = "hp_surface"            # "<Surface> · <Room>"
P_SURFACE_SLOT = "hp_surface_slot"
P_SURFACES = "hp_surfaces"          # scene registry, JSON
P_CM_PER_PX = "hp_cm_per_px"
P_VARIANT_PROP = "hp_variant_prop"  # selector: which property holds the choice (default "Variant")
P_LEAF = "hp_leaf"                  # hand-built door leaf: JSON (kind, hinge, swing, max_deg, rest while open)
P_LEAF_OPEN = "hp_leaf_open"        # hand-built door leaf: 0 closed … 1 open (Object property)

VARIANT_PROP = "Variant"


def join(*parts):
    """Join name parts with the separator, skipping empty parts."""
    return SEP.join(p.strip() for p in parts if p and p.strip())


def split(name):
    """Split a name into its parts. Blender's '.001' duplicate suffix is ignored."""
    base = strip_duplicate_suffix(name)
    return [p.strip() for p in base.split(SEP.strip()) if p.strip()]


def strip_duplicate_suffix(name):
    if len(name) > 4 and name[-4] == "." and name[-3:].isdigit():
        return name[:-4]
    return name


def item_name(label, room):
    """Object name for a thing in a room: '<Label> · <Room>'."""
    if not room:
        return label.strip()
    return join(label, room)


def parse_item(name):
    """'Sofa · Living Room' -> ('Sofa', 'Living Room'). Extra parts stay in the label.

    'Sofa · Living Room · 2' -> ('Sofa', 'Living Room') with number 2 dropped from room.
    Returns (label, room) where room may be None.
    """
    parts = split(name)
    if parts and parts[-1].isdigit():
        parts = parts[:-1]
    if len(parts) < 2:
        return (parts[0] if parts else "", None)
    return (SEP.join(parts[:-1]), parts[-1])


def unique(name, existing):
    """Return name, or 'name · 2', 'name · 3' ... if it is taken."""
    if name not in existing:
        return name
    n = 2
    while join(name, str(n)) in existing:
        n += 1
    return join(name, str(n))


def room_collection(room):
    return join(ROOM_PREFIX, room)


def group_collection(group, room):
    return join(group, room)


def floor_name(room):
    return join(FLOOR_PREFIX, room)


def camera_name(room):
    return join(CAMERA_PREFIX, room)


def selector_name(label, room=None):
    return join(SELECTOR_PREFIX, label, room or "")


def option_collection(index, label):
    """Variant option collection: '<n> · <label>'."""
    return join(str(index), label)


def parse_option_collection(name):
    parts = split(name)
    if parts and parts[0].isdigit():
        return int(parts[0]), SEP.join(parts[1:])
    return None, name


def surface_name(surface, room=None):
    return join(surface, room or "")


def material_name(label):
    label = label.strip()
    return label if label.startswith("MAT ") else "MAT " + label


def check_name(name):
    """Return a list of problems with a name according to the rules (empty list = ok)."""
    problems = []
    if name != name.strip():
        problems.append("leading or trailing spaces")
    if "  " in name:
        problems.append("double spaces")
    if "·" in name and SEP not in name:
        problems.append("separator must be ' · ' with a space on each side")
    for p in split(name):
        if not p:
            problems.append("empty part")
    return problems
