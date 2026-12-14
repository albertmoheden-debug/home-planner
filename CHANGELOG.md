# Changelog

## v0.18.1 (2026-12-14)

- **Setup skips a Blender that will not start:** a half-unpacked or broken Blender on the
  computer no longer stops setup; the next Blender found is used.

## v0.18.0 (2026-12-12)

- **Open hand-built doors:** choose a door leaf someone modelled (a wardrobe door, a room door,
  the front door) and the panel shows an *Open* slider. A knob or handle named
  `<door> · knob` tells which edge the hinge is on and which way it opens; *Other side*,
  *Other way* and *Make it sliding* change that. Doors named like sliding doors slide.
  Closed is exactly where it was. For the AI: `open_leaf(name, amount)` and `leaf_info(name)`.
- **Render with Cycles measures the light first:** a quick test render sets the brightness,
  so a render is no longer dark when the view was set darker. *Render brightness* under the
  button adds to it; the Sky section's slider is now *View brightness* and changes the view only.
- **Quieter panel:** *Cameras* lists only views that are not a room's own camera (those are in
  each room's section). *Variants* and *Measure* start folded.

## v0.17.0 (2026-12-06)

A simpler panel: one section follows what is chosen, nothing in two places.

- **Whole house** (nothing chosen) holds the house's floor, walls and ceiling, plaster on the
  walls, material choices, the rooms as buttons (click one to choose it) and *Check furniture*.
  The separate *Materials* section is gone.
- **A piece of furniture** shows its move tools in the same section; the separate *Move
  Furniture* section is gone.
- A *Whole house* button at the top of the section goes back from a room or a piece.
- *Save Backup Copy* left the panel (the AI makes backups before big changes; `hp.backup()`
  stays). The MCP port shows only when it matters: a second window, or an error.

## v0.16.1 (2026-12-06)

- **Material menus fit the part:** Floor offers floors (those in the house and those made or
  chosen for floors), Walls offers paint and wallpaper, Ceiling ceiling colours. No knobs, glass
  or chrome in the floor menu. `create_color(..., use=("floor",))` makes a floor colour;
  `surface_choices(part)` lists what the panel offers.

## v0.16.0 (2026-12-06)

The panel follows what you choose, the Blender way.

- **Chosen:** a new section at the top shows the settings of what is chosen. Click a room's
  floor (or its collection in the Outliner) for the room: floor, walls and ceiling, its
  skirting and ceiling trim, its camera (or a button that adds one). Furniture and picture
  walls show theirs. Nothing chosen: the whole house. `hp.chosen()` tells the AI the same.
- **Focus:** frames the chosen room, piece or picture wall and hides other rooms, ceilings and
  roofs. *Back* puts everything back, view included (`focus_on`, `unfocus`).
- **Simple Outliner** (in Show and Hide): only collections and things, no modifiers, materials
  or mesh data under each object.
- Show and Hide finds a hand-built room's own collection (Rum / Vardagsrum), not the collection
  that holds every floor.
- Materials shows the whole house; one room's materials are in Chosen.

## v0.15.0 (2026-12-06)

- **Move one part of a group:** when the clicked thing is part of a bigger piece (a chair of
  the dining group), the panel offers *Whole group* or *Just this part*.
- **Sky section:** a *Brightness* slider (the scene's exposure, used by the Materials view and
  renders alike).
- **Materials:** a *Plaster Feel on Walls* button puts the bundled plaster texture on every wall
  colour at once (`set_wall_plaster`).
- **Render with Cycles** uses the same settings as the AI's pictures: GPU, 256 samples, adaptive
  sampling, denoising, AgX with Medium High Contrast.
- `collisions()` says `fixed` (not `wall`) for a stove or another fixed thing in an adopted
  house, and how deep the overlap is.
- Skirting and ceiling trim in adopted houses stop at the hand-built walls' door holes and
  open passages (rays find where the wall behind the trim is missing).
- Room cameras stand in the corner that sees the most floor: in an L-shaped room the inner
  corner, not the tip of one arm, and never inside a tall wardrobe.

## v0.14.0 (2026-12-06)

The panel after the first real use on a whole house: things move where you click them, and a real sky.

- **Move furniture by clicking it:** arrows on the floor under the piece (red and green slide it
  along its width and depth, the white dot moves it freely, the blue ring turns it). The *Make
  Movable* button is gone. A click on a chair takes the whole dining group it belongs to, and
  things in furniture collections (Furniture, Möbler, Växter, Belysning, ...) become movable
  when first moved. Walls, doors, kitchens and pictures never do.
- **Camera button toggles:** click the camera again to look around freely (`leave_camera()`).
- **Sky:** a *Sky* section in the panel and `set_sky` / `clear_sky`. A real sky lights the
  house in the Materials view and in renders, with sliders for where the sun comes from and how
  high it stands. Two skies come with Home Planner (CC0 from Poly Haven, in `assets/`); skies
  fetched with `tools/fetch_polyhaven.py` show up in the list.
- `add_wall_texture(material)` uses the bundled painted plaster when no maps are given.

## v0.13.0 (2026-12-06)

Pictures lit by a real sky, and walls that look painted rather than plastic.

- **`render_views(look="hdri", hdri=...)`:** a sky image (HDRI) lights the house. The sky is
  turned so its sun comes from `sun_azimuth_deg`, and `sun_energy` adds a sharp sun lamp along
  the same line (at `sun_elevation_deg`, lower for long patches on the floor). The file's own
  suns are off for the render; its lamps stay on. `hdri_sun(path)` says where the sun stands in
  an image.
- **`add_wall_texture(material, normal_map, roughness_map)`:** a slight plaster feel on a paint
  colour, projected from the sides at a real size, no UV maps. The colour stays as it is.
- **`tools/fetch_polyhaven.py`:** searches and downloads free (CC0) skies and textures from
  Poly Haven to Documents\Home Planner\assets. Standard library only.
- `render_views(hide=[...])` keeps the light of a hidden lamp shade on.
- recipe-render: the HDRI step and lessons for interior light (shadows are good, one lamp at a
  time, a fixed camera).

## v0.12.0 (2026-12-05)

Two Blender windows at once, and a check of what is in the way before rendering.

- **`check_view`:** before any render, rays from the camera say what stands in the way (the
  sofa 45 %, the ceiling lamp 12 %) and what to hide. `render_views(hide=[...])` leaves those
  things out of the pictures only, the way a photographer moves them.
- **Two Blender windows at once:** a second Blender window moves its MCP server to the next
  free port (9878) by itself. On Windows it would otherwise share 9877 with the first window,
  and nobody would know which one answers. The panel shows the port. Setup now adds two chat
  connections, `blender-1` (9877) and `blender-2` (9878), and finds the `claude` command of the
  Claude desktop app. `hp.connection()` says which file and port a connection reaches;
  AI_RULES says to check it before changing anything.
- AI_RULES: when Blender cannot be reached, ask the person to open it instead of working
  around it with slow background runs.

## v0.11.0 (2026-12-05)

Pictures to order: *"a render towards the picture wall from the middle of the room, every
layout, as JPG 4:5"*.

- **`create_view_camera`:** a level camera at eye height, turned towards what the person wants
  to see and framed so it shows in every option of a selector. It frames with lens shift, so
  walls and frames stay straight. When a wide wall leaves spare height in a portrait frame,
  most of it goes below (table, floor) instead of to the ceiling (`room`). It warns about very
  wide or narrow lenses. `options` frames on some options only, for example to leave out a
  much bigger test layout.
- **`render_views`:** finished JPGs (1080 × 1350 by default) of every option, or some, named
  `00 <option>.jpg` and so on, plus `overview.jpg`. Cycles with AgX, denoising and enough
  bounces. Looks: `as_built` (the file's lights), `daylight` (sky and sun) or `evening` (dim
  sky, warm lamps). `fill` adds a softbox behind the camera. Exposure is measured on a small
  test render. The file's lights, world, settings and chosen option are put back afterwards.
- **`contact_sheet`:** any pictures side by side in one JPG, to compare.
- [prompts/recipe-render.md](prompts/recipe-render.md): ordering pictures in three steps
  (camera, a preview of each look, the final pictures).

## v0.10.1 (2026-11-29)

- **Door panels show in the 3D view:** raised panels now have sloping edges and stand 1.5 cm
  proud. Before, they were flat 8 mm slabs that looked like a plain door in the solid view, so
  changing *Panels* or the number of panels seemed to do nothing.
- **Saved houses get improved node groups:** a door group from an older Home Planner is rebuilt
  when the file opens, and every door keeps its values (`gn.ensure_group`, `hp_build`).
- **Edit dialogs keep the house style:** *This door only* (and the window, trim and cabinet
  dialogs) store only the values the person changed as the part's own values. Before, every
  look value became its own, and the part stopped following its house style.

## v0.10.0 (2026-11-29)

Onboarding that gathers while it installs, and install from a link.

- **Install from a link:** the person writes *"Install Home Planner from <link>"* (the exact
  message is in README and [docs/INVITE.md](docs/INVITE.md)). START.md step 1 gets the folder
  with `gh`, then `git`, then a ZIP the person downloads while signed in. The repository is
  private, so the message itself says how; no password or token ever goes in the chat.
- **Setup in the background:** `-SummaryPath` writes the summary to a file, with `done`, or
  `failed` and the `step` it stopped at.
- **Gather meanwhile** ([prompts/onboarding.md](prompts/onboarding.md)): while setup runs the AI
  makes the house folder and asks one thing at a time (an existing Blender file, the floor
  plan, measurements, heights, the rooms that matter most, furniture, colours, pictures).
  Everything goes into `checklist.md` in the house folder (done, running, waiting), which the
  AI reads first after the chat client restarts.
- [docs/INVITE.md](docs/INVITE.md): how to invite a tester, and the message to send.

## v0.9.0 (2026-11-28)

- **Model from a photo** (`photomodel.py`, [recipe-model-from-photo.md](prompts/recipe-model-from-photo.md)):
  a third way to get furniture, for pieces with no maker's model.
  - `start_photo_model`, then parts in cm: `part_box`, `part_board` (rect, rounded or oval;
    stood on its edge for doors and fronts), `part_cushion`, `part_post`, `part_tube`,
    `part_lathe`, `part_bowl`. `remove_part`, `photo_model_info`, `photo_models`.
  - `photo_material`: wood (grain), fabric, leather, metal or plain, in a colour picked from
    the photo and marked approximate.
  - `fit_group_to_size` scales the parts to the measured size and warns over 15 %.
    `size_from_photo` reads sizes from a folding rule or an A4 sheet in the photo.
  - `compare_with_photo` renders the model next to the photo from about the same angle.
  - `finish_photo_model` joins the parts into one product (status `model from photo`), exact
    to the measured size. It moves, turns and collides like any product.
- **Setup:**
  - The Blender Lab MCP server comes from the source archive of the pinned commit, checksum
    checked. Git is no longer needed. An older Git checkout keeps working.
  - `-PortableBlender` downloads Blender 5.3.0 from blender.org as a zip (checksum checked)
    to `%USERPROFILE%Home PlannerBlender`: no installer, no administrator rights.

## v0.8.0 (2026-11-28)

Fixes from the fresh-machine test and the second-house test (a Hemnet villa from a floor plan
with dimension lines).

- **Setup:**
  - **Allow Online Access** is switched on in Blender's preferences. A new Blender profile
    has it off, and the MCP add-on then never starts (this blocked a fresh install). The
    summary checks it.
  - `-ListBlender` shows which Blender setup would use and what it would change, so the AI
    can ask first. `-BlenderPath` picks another one.
  - Claude Code: `claude` is also looked for outside PATH (the desktop app does not put it
    there). When it is not found, the summary says **NOT DONE** and prints the exact
    `claude mcp add` command. The client is never switched without saying so.
  - The summary names the Home Planner commit and the Blender command, and notes that the
    MCP server uses Blender's own Python.
- **START.md:** how to get the folder, ask which Blender to use, the online-access
  troubleshooting line, run setup again after a Blender upgrade, the UAC prompt with
  `-InstallMissing`, where the MCP add-on really comes from, the full Blender path for the
  example house, and all panel sections.
- **Floor plan tools:**
  - `check_scale` compares printed dimensions before calibrating. On the tested plan the
    overall dimension was 3 % off from the plan's own room dimensions.
  - `find_wall_lines` leaves `thickness_cm` empty before calibration, and flags pieces
    thicker than 40 cm (fireplaces, wardrobes) and pieces outside the house (text,
    dimension lines).
  - `add_door`, `add_window` and `add_opening` take `at_cm=(x, y)`, the centre of the opening,
    and find the segment and offset. `locate_on_wall` does the same on its own.
  - `check_against_plan` renders the walls in red over the plan from above, to check them.
  - `new_house(path)` starts and saves an empty house file. It refuses when something is
    built in the open file, unless `discard_open=True`.
  - `size("<Room>")` gives a room's inside width and depth, for control measurements.
- **Recipe for floor plans:** rewritten from the test: calibrate on a room dimension that
  agrees with the others, the flags, ending inner walls at the face they meet, open passages,
  `at_cm`, asking about heights, the check picture.
- **Tests:** 98 headless tests.

## v0.7.0 (2026-11-28)

Colours, wallpaper, and floors, walls and ceilings per room.

- **Colours:** `create_color` from a hex or RGB code (exact), an NCS code (converted by
  formula and marked approximate), or a colour the AI picked from a description or photo
  (marked approximate, with its source). `ncs_to_hex` converts on its own.
- **Wallpaper:** `straighten_photo` straightens and measures a flat thing in a photo (with
  an A4 sheet, a folding rule or a known size), and `create_wallpaper` puts it on a material
  at its real pattern size, projected so no UV maps are needed.
- **Room surfaces:** `set_room_surface(part, material, room=None)` for `floor`, `walls`
  and `ceiling`.
  - Without a room it is the house default; every room without its own value follows it.
  - Walls are painted on the room's side only, so a wall between two rooms can have two
    colours. The paint follows when a door or opening rebuilds a wall.
  - Removing a choice restores how the surface was built.
  - Works on adopted houses: the walls passed to `adopt_house`, and ceilings in
    `Innertak · <Room>` collections (faces that face down).
  - `room_surfaces()` lists every room's choices, where they come from and whether the
    colour is approximate.
- **`adopt_house(fixed=...)`:** fixed things (a kitchen, a stove, a shower) block furniture
  but are not painted with the walls.
- **Panel:** *Materials* has *Whole house* and a room picker with *Floor*, *Walls* and
  *Ceiling*, and a note for approximate colours.
- **Example house:** oak floors in the whole house, stone in the bathroom and a green
  living room from an NCS code, instead of a *Floors* choice for three rooms.
- Tried on a copy of a real 17-room house: painting the living room walls took 0.16 s,
  and removing the colour brought the original back.
- **Documentation:** `prompts/recipe-colors-and-surfaces.md`.
- **Tests:** 93 headless tests, 7 of them for colours and surfaces.

## v0.6.1 (2026-11-28)

- **`adopt_house`:** a piece's room comes from the nearest collection, going up the tree,
  that is a real room. A sub-collection such as `Denon Home · ljud` no longer becomes a
  room called "ljud", and a group in its own collection (`Matgrupp`) finds its room.
- **Recipe for existing houses:** extra floor prefixes (`Trädäck`), and which fixed things
  to pass as obstacles.
- Tried on a fresh copy of a real 17-room house: every room and piece found, both
  existing selectors (a 13-layout picture wall and three wardrobe options) work as they
  are, and there are no false collisions.

## v0.6.0 (2026-11-28)

Wardrobes. Every part in the parametric plan (doors, windows, trim, kitchens, wardrobes)
is now built.

- **Wardrobe runs:** `add_wardrobe` puts frames side by side along a wall segment.
  - Interiors: `Rail` (a shelf and a clothes rail), `Shelves` (1–8) and `Drawers` (three
    drawers with a rail above).
  - Doors: `Hinged` (one door on frames up to 60 cm, two on wider ones, with an *Open*
    slider), `Sliding` (panels on two tracks across the run, with an *Open* slider) or
    `None`.
  - `set_wardrobe` changes the whole run (doors, height, depth, start); `set_part` changes
    one frame, and the frames after it move along.
  - `warnings` lists a wardrobe that covers a door or window or stands in a door's swing.
- **Node groups:** `HP Wardrobe v1` and `HP Sliding Doors v1`; house styles `Wardrobes`
  and `Sliding doors`.
- **Collisions:** furniture collides with wardrobes. Hidden kitchens and wardrobes (for
  example in another variant) no longer count.
- **Commands:** `add_wardrobe`, `set_wardrobe`, `wardrobe_info`, `wardrobes_list` and
  `remove_wardrobe`.
- **Panel:** a *Wardrobe* section with *Edit Wardrobe…* and the *Open* slider.
- **Example house:** the wardrobe variant uses parametric wardrobes. The new warning showed
  that the sliding wardrobe stood in front of the bathroom door; it now stands beside it.
- **Documentation:** `prompts/recipe-wardrobe.md`.
- **Tests:** 86 headless tests, 9 of them for wardrobes.

## v0.5.0 (2026-11-28)

Kitchens.

- **Kitchen runs:** `add_kitchen` puts base cabinets side by side along a wall segment,
  with an optional row of wall cabinets and a worktop on top.
  - Module types: `Doors` (1–2), `Drawers` (1–4), `Sink` (with a sink rim and a tap on the
    worktop), `Oven` (with a drawer below), `Dishwasher` and `Open`. Wall cabinets: `Doors`
    and `Open`.
  - Changing one module's width moves the cabinets after it, and the worktop follows.
  - `warnings` lists cabinets in front of windows or doors, and cabinets in a door's swing.
  - The room side is found by itself; a wall with rooms on both sides asks for `room=`.
- **Node groups:** `HP Cabinet v1` (carcass, plinth, fronts, handles, oven, sink, open
  shelf), `HP Cabinet Front v1` (one front with its Shaker frame and handle) and
  `HP Worktop v1`.
- **House styles:** `Kitchen` (front style `Flat` or `Shaker`, handles `Bar`, `Knob` or
  `None`, plinth height and materials) and `Worktop` (thickness, overhang, material).
- **Collisions:** furniture that stands in a kitchen collides with it (`kind: "fixture"`).
- **Commands:** `add_kitchen`, `kitchen_info`, `kitchens_list` and `remove_kitchen`;
  `set_part`, `reset_part`, `part_info` and `set_style` work on cabinets and worktops.
- **Panel:** a *Kitchen* section with *Edit Cabinet…* and quick material choices for the
  fronts and the worktop.
- **Example house:** a parametric kitchen replaces the product box and the *Fronts*
  surface. The hall wall no longer overlaps the wall it meets, which rendered a black
  strip.
- **Documentation:** `prompts/recipe-kitchen.md`; `docs/PARTS.md` describes runs and why
  node groups should stay small.
- **Tests:** 77 headless tests, 9 of them for kitchens.

## v0.4.0 (2026-11-28)

Skirting and ceiling trim.

- **Trim (`HP Trim v1`):** skirting (golvlist) and ceiling trim (taklist) along each
  room's walls, with mitred corners.
  - Profiles `Flat`, `Stepped` and `Rounded`, with height, thickness and material inputs.
  - Two house styles from the start: `Skirting` (flat, 7 × 1.2 cm) and `Ceiling trim`
    (stepped, 4.5 × 2 cm).
  - Skirting stops at door openings and their architraves, and at windows that reach the
    floor. Ceiling trim stops at openings that reach the ceiling.
  - Trim follows by itself when a door or opening is added, moved or resized, or when the
    door style changes the architraves.
- **Commands:** `add_skirting`, `add_ceiling_trim` (one room, or every room that has none
  yet), `trim_info` (with the length for a shopping list) and `trims_list`. `set_part`,
  `reset_part`, `set_style` and `check` work on trim too.
- **Panel:** a *Trim* section with *Edit Trim…* (this room or the whole style).
- **Example house:** skirting in every room and ceiling trim in the living room.
- **Documentation:** `prompts/recipe-trim.md`; `docs/PARTS.md` describes parts that
  follow other parts.
- **Tests:** 68 headless tests, 8 of them for trim.

## v0.3.0 (2026-11-28)

Parametric windows, and shared code for all parametric parts.

- **Windows (`HP Window v1`):**
  - Parts: frame (karm), 1–3 casements (bågar) that open outwards, glazing bars (spröjs)
    across and down, a window board inside and a sill (bleck) outside, plus material inputs.
  - The wall opening decides where the window is, how large and at what sill height; the
    window's inputs decide how it looks.
  - The inside is found by itself from the rooms on either side of the wall.
- **Commands:** `add_window`, `window_info`, `windows_list` and `part_info`.
  - `set_part`, `reset_part`, `set_style` and `check` now work on doors and windows.
  - `set_style` finds the kind of part from the style name, or takes `kind="window"`.
  - `check(fix="part")` resizes the opening to the part (`fix="door"` still works).
- **Shared code (`parts.py`):** house styles, own values and unit conversion are written
  once for every kind of part. Skirting, kitchen modules and wardrobes will use it too.
- **Panel:** a *Window* section with the size, sill height, casements and house style,
  *Edit Window…* (this window or the whole style), *Flip inside and outside* and an
  *Open* slider.
- **Example house:** four windows in one house style, one of them a bathroom window with
  one casement.
- **Documentation:** `prompts/recipe-windows.md`, and `docs/PARTS.md` describes the shared
  code.
- **Tests:** 60 headless tests, 10 of them for windows.

## v0.2.0 (2026-11-28)

Parametric parts with Geometry Nodes, starting with doors.

- **Doors (`HP Door v1`):**
  - Parts: frame, architraves on both sides, leaf (`Flat`, `Panels` or `Glass`, chosen
    in a dropdown), handles, opening angle and material inputs.
  - The node group is built from code (`gn.py`), so no .blend asset is shipped.
- **Commands:** `add_door`, `set_part`, `reset_part`, `set_style`, `door_info`,
  `doors_list` and `check`.
  - The wall opening decides where a door is and how large; the door's inputs decide how
    it looks.
  - House styles (`Interior doors`, `Front door`) can be overridden per door.
  - `check()` finds doors that drifted from their opening and fixes them in either
    direction.
- **Door swing in collisions:** furniture in a door's 90° swing area collides
  (`kind: "door swing"`). In the example house this found a coffee table placed in a
  doorway.
- **Panel:** a *Door* section with the size, style and house style, *Edit Door…* (this
  door or the whole style), flip hinge, flip side and an *Open* slider.
- **Blender 5.3:** modifier inputs are read and written through
  `modifier.properties.inputs`, with a fallback for older versions.
- **Example house:** three interior doors with two panels, plus a green front door with a
  style of its own.
- **Documentation:** `docs/PARTS.md` describes the pattern for the next parts (windows,
  skirting, kitchen), and `prompts/recipe-doors.md` covers doors.
- **Tests:** 50 headless tests, 8 of them for doors.

## v0.1.2 (2026-11-28)

- **`adopt_house` / `remove_adoption`:** use a house that was built by hand, without
  renaming, moving or deleting anything.
  - Floors become rooms, with the name taken from `<Golv/Floor> · <Room>`.
  - Walls become obstacles, and collisions use their real mesh, so doors are holes.
  - Furniture collections become movable pieces. Groups (an empty with parts) move as one.
  - A dry run is the default. Pieces whose origin lies outside the piece are flagged.
  - Tried on a copy of a real 16-room house: 16 rooms, 85 wall pieces, 12 pieces of
    living room furniture, no false collisions, and a room camera with a render.
- **Collisions:**
  - Things under 2 cm high (rugs, mats) never block.
  - Groups are tested part by part instead of as one large box.
- **Recipe:** `prompts/recipe-existing-house.md`, linked from AI_RULES and START.

## v0.1.1 (2026-11-28)

- **`fetch_product.py ikea`:** when IKEA's 3D data service refuses (401, which is common
  today), the tool takes the model link that the public product page contains.
  - Files are named `ikea_<article>.glb`, and the answer gives an absolute path.
  - Tested live on DYVLINGE: the model matches the product page exactly (63 × 75 × 68 cm).

## v0.1.0 (2026-11-28)

The first complete version. Everything in v0.1.0-early, plus:

- **Example house:** `examples/build_example_house.py` builds a made-up house with
  four rooms, doors, windows, furniture (two generated models that show import and
  merging), a wardrobe variant, two material surfaces, a picture, cameras and daylight.
- **Tests:** for pictures from a synthetic perspective photo, and for the example house
  (built, saved, opened again, every command run on it). 40 tests in total.
- **GitHub Actions:** the workflow is prepared (Linux, Blender 5.3): validate, test,
  build the example.
- **Measuring tool:** works in orthographic views (the plan camera) and shows the
  distance along the floor when the points are at different heights.
- **Materials:** surface material options survive saving the file.
- **Setup:**
  - the MCP add-on is installed from the pinned v1.0.0 zip (checksum checked) into
    Blender's own lab.blender.org repository, with the same module path as when it is
    installed from the extension browser
  - Blender's own Python is used for the MCP server, so no separate Python is needed
  - Blender's warnings no longer stop the script
- **START.md:** dry-run from a fresh clone in an empty folder (see `docs/TESTING.md`).

## v0.1.0-early (2026-11-28)

The first version for testers: walls, furniture, cameras and the panel.

- **Floor plan to walls:**
  - the floor plan as a background image
  - scale from one known measurement (`calibrate_floorplan`)
  - wall detection that gives both wall faces in pixels (`find_wall_lines`)
  - `draw_walls` with mitred corners and face lengths, `add_opening` for doors and
    windows, `add_room`
- **Real products:** `place_product` imports the maker's model (glb, gltf, obj, fbx, usd,
  stl, dae) and merges multi-part models into one object. It fixes unit errors and
  width/depth swaps and flags differences over 1 cm from the product page. Without a
  model it places a labelled size box, and it reuses the mesh for repeated products.
  `tools/fetch_product.py` downloads IKEA models (rotera) or lists the model links on a
  maker's page, for personal use.
- **Furniture:** locked to the floor, collision checks against walls (with holes for
  doors and windows) and other furniture, `move_furniture` undoes blocked moves, and the
  panel shows collisions live.
- **Measuring:** `distance`, `gap` and `size`, plus a two-click measuring tool with
  snapping and cm on screen.
- **Cameras:** one per room at eye height, a plan camera, and Walk.
- **Variants:** selectors with named options (compatible with older `Layout`/`Variant`
  empties).
- **Materials:** a choice per surface. **Groups:** show and hide rooms and categories.
- **Pictures from photos:** straightened, and scaled from an A4 sheet, a ruler
  (perspective) or a measured size.
- **Beginner panel:** in the sidebar, tab "Home Planner". The fast view is the default
  and Cycles runs only on request.
- **Setup:** `tools/setup.ps1` installs Blender Lab MCP (server pinned, add-on v1.0.0
  from lab.blender.org), Home Planner and the chat client registration, and is safe to
  run again.
- **Documentation:** naming specification, AI rules and recipes, and START.md.
- **Feedback:** the issue form "Where did you get stuck?" and `docs/FEEDBACK.md`.
- **Tests:** headless tests (`tests/run_tests.ps1`).
