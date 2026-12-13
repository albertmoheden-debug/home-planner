# Home Planner (working title)

Plan your home in Blender together with an AI. The AI builds and changes the house through
the chat. You look around, jump between rooms, choose options and materials, show and hide
things, and move furniture.

**Status:** an early test version for Windows and Blender 5.1+ (tested on 5.3).

## Getting started

Write this in your AI chat (Claude Code works best):

> Install Home Planner from https://github.com/albertmoheden-debug/home-planner. Read
> START.md in it and set everything up.

The AI installs everything in the background and asks about your home meanwhile: the floor
plan, a few measurements, the rooms that matter most, furniture and colours. Already have
the folder? Open it in the chat and write *"Read START.md and set everything up."*

## What is in here

| Folder | What |
|---|---|
| `addon/home_planner/` | Blender add-on: commands for the AI and the beginner panel |
| `prompts/` | rules and recipes for the AI (floor plan to walls, real products, does it fit, and more) |
| `examples/` | a made-up example house, built by a script |
| `tests/` | headless tests: `.\tests\run_tests.ps1` |
| `tools/` | `setup.ps1` (install everything) and `fetch_product.py` (download a maker's 3D model for personal use) |
| `docs/` | the naming rules (the specification), feedback, notes |

## What the add-on does

- **Floor plan to walls:** the plan as a background, scale from one known measurement,
  wall detection, walls with doors and windows, rooms.
- **Parametric parts:** doors, windows, skirting and ceiling trim, kitchens and wardrobes
  are built from values (Geometry Nodes), not modelled by hand. House styles change every
  part of a kind at once; one part can keep values of its own.
- **Real products:** the maker's 3D model is imported, multi-part models are merged, the
  size is checked against the product page and differences are flagged. Without a model,
  a labelled size box is placed.
- **Furniture from a photo:** when there is no maker's model, the AI builds the piece from
  simple parts after a photo, exact to the measured size, and checks it next to the photo.
- **Furniture:** locked to the floor (X/Y and turning), with collision checks against
  walls and other furniture.
- **Measuring:** cm between points or objects, and the free space between furniture.
- **Cameras:** one per room plus a plan view, and walking around.
- **Variants:** a named dropdown that shows one option at a time.
- **Materials:** a choice per surface.
- **Pictures from photos:** straightened and scaled from an A4 sheet or a ruler.

The AI calls the same commands as the panel: `import bl_ext.user_default.home_planner.api as hp`,
then `hp.help()`.

## Privacy and licences

- Your floor plans, photos, .blend files and downloaded models stay on your computer. In
  this repository, `private/` is ignored by git for local tests.
- Makers' 3D models are for personal use. They are never committed or shared.
- Home Planner is licensed under GPL-3.0-or-later (see `LICENSE`).
