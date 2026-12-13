# Naming rules (specification)

Home Planner reads and writes Blender scenes by name. These rules are the contract between
the add-on, the AI and you. The add-on follows them when it creates things, and
`hp.check_names()` reports names that break them. The code that holds the rules is
[`addon/home_planner/naming.py`](../addon/home_planner/naming.py).

## Separator

Parts of a name are joined with **` · `**: a space, a middle dot (U+00B7) and a space.

`Sofa · Living Room` is correct. `Sofa·Living Room` and `Sofa - Living Room` are not.

## Things in rooms: `<Label> · <Room>`

| Example | Meaning |
|---|---|
| `KIVIK 3-seat sofa · Living Room` | a product in the living room |
| `Chair · Kitchen · 2` | the second chair with the same name |
| `Floor · Kitchen` | the room's floor; it defines the room's shape |
| `Camera · Kitchen` | the room's camera |
| `Picture Yellow whales · Living Room` | a picture |
| `Walls` / `Outer walls` | walls belong to the house, not a room |

The **label** is what people call the thing. Use the product name when there is one. The
**room** is the last part, unless the last part is a number.

## Collections

```
House
  Walls                        all walls (hp_kind = wall)
Rooms
  Room · Kitchen               the floor object lives here
    Furniture · Kitchen        group collections: "<Group> · <Room>"
    Appliances · Kitchen
    Variants · Kitchen
      Wardrobes · Kitchen      one collection per selector
        0 · Current            option collections: "<n> · <label>"
        1 · Sliding doors
Work in Progress               unplaced imports, tests, things without a room
  Photo Model · Cat tree       a photo model draft: its parts are "<Model> · <Part>"
References                     floor plan images, measuring helpers (not rendered)
Cameras and Lights
```

The groups are `Furniture`, `Appliances`, `Fixtures`, `Lighting`, `Decor`, `Pictures` and
`Variants`. The panel's *Show and Hide* section switches rooms and groups with the eye
(the Outliner's eye, never "Disable in Viewports").

## Variant selectors

- **The selector** is an empty called `Selector · <Label> · <Room>`, for example
  `Selector · Wardrobes · Bedroom`.
- **The choice** is an integer property `Variant` with named items: `0 · Current`,
  `1 · Sliding doors` and so on. The panel shows it as a dropdown.
- **The options** are child collections named `<n> · <label>` under the selector's
  collection.
- **The wiring:** every object in option *n* has drivers on `hide_viewport` and
  `hide_render` with the expression `v != n`, where `v` reads the property.
  `hp.sync_selector()` rewires the drivers after objects have been added by hand.

Houses built before Home Planner do not need these names: `adopt_house` tags floors,
walls and furniture where they are (see prompts/recipe-existing-house.md).

Older selectors are recognised as well: an empty with any integer property that has named
items, for example `Layout` on `Picture wall · Dining Room`.

## Material surfaces

- **A surface** is named `<Surface> · <Room>`, for example `Fronts · Kitchen`.
- **Objects that belong to it** carry `hp_surface = "Fronts · Kitchen"` and
  `hp_surface_slot` (the material slot that changes, default 0).
- **The options** are ordinary materials named `MAT <name>`, such as `MAT Oak Veneer`.
- **The registry** lives on the scene as `hp_surfaces` (JSON), holding each surface's
  options and the current choice.

Keep other material roles (handles, glass, appliances) out of a surface, so that changing
the fronts never changes them.

## Custom properties

Everything Home Planner stores starts with `hp_`:

| Property | On | Meaning |
|---|---|---|
| `hp_kind` | objects | `wall`, `floor`, `product`, `picture`, `selector`, `camera`, `floorplan`, `label`, `photo_part` |
| `hp_room` | objects | room name |
| `hp_size_cm` | products | size from the product page (width, depth, height); 0 = not stated |
| `hp_model_size_cm` | products | size of the imported model |
| `hp_deviation_cm` | products | model minus product page |
| `hp_status` | products | `model ok`, `model deviates`, `size box` or `model from photo` |
| `hp_flags` | products | warnings in plain words, separated by `; ` |
| `hp_source_url`, `hp_model_path` | products | where the product and the model came from |
| `hp_movable` | furniture | can be moved on the floor; locks keep Z, tilt and scale fixed |
| `hp_allow_overlap` | furniture | skip collision checks (for example chairs pushed under a table) |
| `hp_obstacle` | adopted walls | hand-built wall; collisions use its real mesh |
| `hp_group_root` | adopted empties | a piece made of several objects (moves and collides as one, tested part by part) |
| `hp_adopted` | anything | tagged by `adopt_house`; `remove_adoption()` removes the tags |
| `hp_wall` | walls | the wall definition (points, thickness, height, openings) as JSON |
| `hp_cm_per_px` | floor plan | calibrated scale |
| `hp_wall_surface` | adopted walls | painted per room by `set_room_surface` (things passed as `fixed` are not) |
| `hp_room_surfaces` | scene | JSON: house defaults and each room's own floor, walls and ceiling material |
| `hp_color` | materials | JSON: where a colour came from (hex, rgb, ncs, wallpaper), and whether it is approximate |
| `hp_orig_material` | floors | the material before painting, restored when the choice is removed |
| `hp_orig_material_index` | wall and ceiling meshes (face attribute) | each face's material before painting |
| `hp_ui_room` | scene | the room the panel's *Materials* section shows |
| `hp_door` | doors | JSON: wall, opening id, house style, own values (overrides) |
| `hp_styles` | scene | JSON: door house styles, e.g. `Interior doors` |
| `hp_window` | windows | JSON: wall, opening id, house style, own values, inside (+1 or -1 on the wall normal) |
| `hp_window_styles` | scene | JSON: window house styles, e.g. `Windows` |
| `hp_trim` | skirting, ceiling trim | JSON: room, where (`floor` or `ceiling`), ceiling height, house style, own values |
| `hp_trim_styles` | scene | JSON: trim house styles, e.g. `Skirting`, `Ceiling trim` |
| `hp_cabinet` | kitchen cabinets | JSON: kitchen run, row (`base` or `wall`), index, house style, own values |
| `hp_worktop` | worktops | JSON: kitchen run, house style, own values |
| `hp_kitchens` | scene | JSON: kitchen runs (wall, segment, side, offsets, sizes, modules) |
| `hp_cabinet_styles`, `hp_worktop_styles` | scene | JSON: house styles `Kitchen` and `Worktop` |
| `hp_wardrobe` | wardrobe frames | JSON: wardrobe run, index, house style, own values |
| `hp_sliding_doors` | sliding doors | JSON: wardrobe run, house style, own values |
| `hp_wardrobes` | scene | JSON: wardrobe runs (wall, segment, side, offset, sizes, doors, frames) |
| `hp_wardrobe_styles`, `hp_sliding_door_styles` | scene | JSON: house styles `Wardrobes` and `Sliding doors` |
| `hp_photo_model` | photo model drafts (collections), finished photo models | JSON: name, photo, measured size; on the product also the number of parts and the scale used |
| `hp_leaf` | hand-built door leaves | JSON: hinge or slide, hinge edge, swing, largest angle, and the closed position while open |
| `hp_leaf_open` | hand-built door leaves | how far it is open, 0 to 1 (the panel's *Open* slider) |
| `hp_photo_material` | materials | JSON: kind (wood, fabric, leather, metal, plain), colour, approximate |

Doors are named `Door · <Room>` (the room they open into) and live in `House > Doors`.
Windows are named `Window · <Room>` (the room on the inside) and live in `House > Windows`.
Skirting and ceiling trim are named `Skirting · <Room>` and `Ceiling trim · <Room>` and
live in `House > Trim`.
Kitchen parts are named `Cabinet · <Room>`, `Wall cabinet · <Room>` and `Worktop · <Room>`
(with ` · 2`, ` · 3` … when there are more) and live in `House > Kitchen`. The run is called
`Kitchen · <Room>`.
Wardrobe parts are named `Wardrobe · <Room>` (one per frame) and `Sliding doors · <Room>`
and live in `House > Wardrobes`. The run is called `Wardrobe · <Room>` after its first frame.
Their Geometry Nodes groups are `HP Door v1`, `HP Window v1`, `HP Trim v1`, `HP Cabinet v1`
(with `HP Cabinet Front v1` inside it), `HP Worktop v1`, `HP Wardrobe v1` and
`HP Sliding Doors v1`; parametric parts follow
`HP <Part> v<N>` (see [PARTS.md](PARTS.md)). Wall openings carry a stable `id` that doors
and windows refer to.

## Units and axes

- Commands take **centimetres** and **degrees**. Blender stores metres.
- Plan coordinates: x to the right, y up (north on the plan), (0, 0) at the calibration
  origin.
- A product's width runs along its X axis, its depth along Y with the front facing −Y,
  and its height along Z. The origin sits at the bottom centre.
