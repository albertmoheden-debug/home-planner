# Parametric parts (Geometry Nodes): how they are built

Doors, windows, trim (skirting, ceiling trim), kitchens and wardrobes are built this way.

## Who decides what

| | Python command | Geometry Nodes group |
|---|---|---|
| decides | **where**: which wall, opening, room, along which edges | **how it looks**: profile, sizes, style, number of panels, materials |
| the truth for | position, opening size (the wall's opening data) | everything else |
| changed by | the AI (`add_door`, `set_part`) and panel buttons | the house style, a part's own values, the modifier panel |

Python keeps the two in step. `check()` finds drift, for example when someone types a new
width in the modifier panel. `check(fix="wall")` moves the door back to its opening, and
`check(fix="part")` resizes the opening to the part (`fix="door"` still works).

## House style and own values

- **House style:** each kind of part follows one, such as `Interior doors`, `Front door` or
  `Windows`. Each kind keeps its own styles on the scene (`hp_styles` for doors,
  `hp_window_styles` for windows).
- **Changing the style** (`set_style`) changes every part that follows it.
- **Own values:** a part can keep values of its own (`set_part(name, style="Glass")`).
  They are stored in the part's JSON (`hp_door`, `hp_window`) under `overrides` and survive
  style changes.
- **Resetting:** `reset_part` removes the own values.
- **In the panel:** *Edit Door…* asks whether a change is for this door only or for all
  doors in the style. *Edit Window…* works the same way.

## Shared code: `parts.py`

Each kind of part registers a `parts.Kind`: its node group, modifier, JSON property, style
registry, parameters (with their units: a cm factor, `int`, `bool`, `menu` or `material`)
and defaults. The commands `set_part`, `reset_part`, `part_info`, `set_style` and `check`
find the kind from the object (or the style name) and call that kind's module. A new part
needs a module with `build_group`, an `add_…` command, `set_part`, `reset_part`, `info`
and `check_issues`, plus its `Kind`.

## Parts that follow other parts

Trim follows the room outline and stops at openings, so it must change when a door moves.
`parts.changed()` runs the functions in `parts.ON_CHANGE` after any wall opening changes
(`walls._apply`), after a door is added or changed and after a style change. Trim registers
`trims.refresh_all` there. Its outline is a mesh of thin strips with the point attributes
`hp_miter` (the direction into the room, scaled for exact mitres) and `hp_inner`; the
nodes push the inner side out by the thickness and extrude it up.

## Runs of parts (kitchens, wardrobes)

A kitchen is a run: its definition (wall, segment, side, offsets, sizes and the list of
modules) lives on the scene in `hp_kitchens`, and every cabinet points to its run, row and
index. `_layout` places every part from the definition, so changing one width moves the
others. Sizes and module types are layout (Python); fronts, handles and materials are the
house style (nodes).

Keep node groups small: Blender gets slow when one group has more than a few hundred
nodes, because every new node and link updates the whole tree. Build a repeated piece
(a cabinet front) as a group of its own and use it as one node (`Tree.call`). This took the
cabinet group from 1423 nodes and 8 s to 233 nodes and 0.3 s.

## Node groups

- **Built from code:** node groups are built from Python (`gn.Tree`) the first time they are
  needed. No .blend asset file is shipped, so the group always matches the user's
  Blender version and every change shows up as plain code in git.
- **Names:** `HP <Part> v<N>`, for example `HP Door v1`. A new version gets a new name,
  so existing houses keep working and can be upgraded on purpose.
- **Inputs:**
  - Lengths are in metres with the Distance subtype, and the AI's parameters are in cm
    (the `STYLE_PARAMS` mapping).
  - One dropdown is exactly one Menu Switch node (`Tree.menu_index`). Several switches on
    one menu input make Blender drop the options.
  - Materials are inputs too, so material choices work like any other value.
- **Reading and writing inputs:** use `gn.get_input` and `gn.set_input`. Blender 5.3
  keeps modifier inputs in `modifier.properties.inputs`, while older versions use ID
  properties, and the helpers handle both.
- **Avoid overlapping boxes:** Cycles renders their shared corners black, so pieces
  must meet, not overlap.

## Tests

Every part gets headless tests that read the evaluated geometry. For doors these cover:

- the overall size and the materials
- the opening side
- the styles
- size changes reaching the wall
- drift detection
- the swing area in the collision checks
- the panel operators

## Next parts (ideas, not agreed)

| Part | Where (Python) | How (nodes) |
|---|---|---|
| Bathroom | a run along a wall, like kitchens | vanity units, mirror cabinets, a shower screen |
| Stairs | between two floors | treads, risers, stringers, railing |
| Radiators | under windows | panels, size, connections |
