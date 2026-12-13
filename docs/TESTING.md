# Testing

## Automatic (headless)

```powershell
.\tests\run_tests.ps1            # all tests
.\tests\run_tests.ps1 -k Picture # only tests whose name contains "Picture"
```

The tests run `blender -b --factory-startup` in a separate process, so they never touch an
open Blender or your preferences. The same tests run on GitHub Actions
(`.github/workflows/tests.yml`, Linux, Blender 5.3) once the repository is on GitHub.

| File | Covers |
|---|---|
| `test_naming.py` | the naming rules |
| `test_geom.py` | wall corners, openings, collision maths |
| `test_floorplan.py` | a generated plan: wall detection, calibration, pixels to cm, walls |
| `test_walls_rooms.py` | walls, openings, rooms, errors |
| `test_products_furniture.py` | model import and merging, unit errors, flags, size boxes, moving, collisions, doors |
| `test_cameras_variants.py` | cameras, selectors (also older 'Layout' ones), surfaces, groups, help |
| `test_pictures.py` | a synthetic photo taken at an angle: A4 and ruler sizing, straightening |
| `test_fetch_product.py` | `fetch_product.py` with a fake network (IKEA and a maker page) |
| `test_doors.py` | doors: evaluated size and materials, opening side, styles and house styles, size changes in the wall, drift and `check`, swing area, panel operators |
| `test_adopt.py` | adopting a hand-built house: rooms, wall meshes as obstacles, groups, rugs, undo |
| `test_example_house.py` | builds the example house, saves it, runs the commands on the saved file |

## By hand before a release

What headless tests cannot see. For v0.1.0, this was checked with a separate Blender window
(`--enable-event-simulate`) and a separate preferences folder (`BLENDER_USER_RESOURCES`):

- [x] The extension builds and validates (`blender -c extension validate addon/home_planner`).
- [x] Installed as an extension, the panel draws without errors and shows the live
      collision warning.
- [x] The *Move* button moves furniture in X/Y only, with Z unchanged.
- [x] The *Measure* tool measures by clicking, also in the orthographic plan view.
- [x] The floor plan image lines up with the calibrated walls in the plan view.
- [x] `tools/setup.ps1` works in an empty profile, and a second run changes nothing.
- [x] START.md, dry run from a fresh clone in an empty folder:
  - setup
  - building the example house
  - the connection test through blmcp over stdio (like a chat client) against Blender
    with the example open
- [x] `adopt_house` on a copy of a real hand-built house (16 rooms, 85 wall pieces). The
      copy was never saved.
  - no false collisions after the rug and group fixes
  - furniture blocked by the walls it stands against
  - a room camera with a render
- [x] Doors in v0.2.0, checked in a separate Blender window:
  - the *Door* panel draws, with the open slider
  - a Cycles close-up of the three styles shows clean architrave corners
- [ ] Walk navigation and the panel on a tester's computer.
- [x] `fetch_product.py ikea` live, on DYVLINGE 00581918 (2026-11-28):
  - IKEA's 3D data service answered 401
  - the tool took the model link from the product page (1.0 MB glb)
  - `place_product` with the product page size 63 × 75 × 68 cm gave `model ok`, with no
    deviation
