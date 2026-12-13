# Recipe: from floor plan to walls

This is the hardest step for most people, so take it slowly and check it with them. The
goal is walls in the right size, rooms with floors, and one camera per room. The person's
job is to give you the plan, one known measurement (unless the plan has dimension lines)
and two control measurements from home.

## 1. Get the plan and start the file

- Ask for the floor plan as an image (PNG or JPG; for a PDF, ask for a screenshot or
  export one page at high resolution). Estate agent plans are fine.
- Make the house folder **outside this repository**, for example
  `Documents\Home Planner\My House\` with `plans\`, `photos\` and `renders\`. Save the plan
  as `plans\floor-plan.png`. It stays private.
- Start the house file. It is saved at once, so backups work:

```python
import bl_ext.user_default.home_planner.api as hp
hp.new_house(r"C:\Users\...\Documents\Home Planner\My House\My House.blend")
result = hp.add_floorplan(r"C:\Users\...\Documents\Home Planner\My House\plans\floor-plan.png")
```

`new_house` refuses when something is built in the open file: ask the person before you
pass `discard_open=True`. The plan is shown flat on the floor and is never rendered.

## 2. Calibrate the scale

1. Run `hp.find_wall_lines()`. It lists straight wall pieces with both faces in pixels:
   `from_px` and `to_px` across the wall, and `span_px` along it. Vertical walls give
   x pixels and horizontal walls give y pixels. `thickness_cm` stays empty until you have
   calibrated: before that the numbers are pixels, not cm.
2. **The plan has dimension lines** (most new and many agent plans do): calibrate on the
   longest **room** dimension, between the two inner wall faces it measures. Do **not**
   start from the overall outside dimension: on a tested Hemnet plan it was 3 % off from the
   plan's own room dimensions, which makes every room 15–20 cm too small. Check two or three
   other printed room dimensions first:

```python
result = hp.check_scale([[[543, 1600], [873, 1600], 560],      # living room width
                         [[80, 1650], [316, 1650], 400],        # bedroom width
                         [[1680, 700], [1680, 918], 370]])      # bedroom depth
```

   Calibrate on one that agrees with the others (`agrees: true`). If several disagree, ask
   the person for one length they can measure at home.
3. **No dimension lines:** ask the person for **one long length they know**, for example
   "the living room is 487.5 cm wide inside". Longer is better. Find the two faces it runs
   between.
4. Calibrate, choosing the house's outer top-left corner as the origin:

```python
result = hp.calibrate_floorplan([724, 500], [1099, 500], 487.5, origin_px=[449, 241])
```

## 3. Read the corners, then draw the walls

- **Corners:** do not guess corners from the picture. Use the numbers from
  `find_wall_lines` (run it again after calibrating, for `thickness_cm`). A wall's centre is
  (from_px + to_px) / 2.
- **Flags:** a piece flagged *thicker than 40 cm* is usually a fireplace, a chimney or a
  wardrobe band next to a wall. A piece flagged *outside the house* is text or a dimension
  line. Look at the plan before you use either.
- **Missing pieces:** short stubs, closet walls and thinly drawn walls (a garage door) are
  often not found. Read them from the picture and check them in step 7.
- **Gaps:** the gaps between pieces of the same wall are doors, windows or open passages.
  Thin lines in a gap usually mean a window, an arc means a door, and nothing means a
  passage.
- **Outer walls:** draw them as one closed polyline through the wall centres, using the
  thickness you measured on the plan. Real outer walls are about 25–40 cm; if the plan's
  thickness is far outside that, ask the person.
- **Inner walls:** draw them as open polylines, about 10–15 cm thick, and **end them at the
  inner face of the wall they meet**, not at its centre. Walls that overlap render with
  black seams.
- **Coordinates:** convert pixels with `hp.px_to_cm(...)`.

```python
outer = hp.px_to_cm([[459.5, 250], [1108, 250], [1108, 1253], [459.5, 1253]])
result = hp.draw_walls(outer, thickness_cm=23.4, closed=True, name="Outer walls")
```

`draw_walls` returns each segment's length on the drawn line and on both faces.

## 4. Rooms

Add each room from its **inside** faces. The floor defines the room for cameras, colours,
doors and windows. Start with the main rooms; small or L-shaped ones can come later
(`add_room` takes any polygon).

```python
result = hp.add_room("Living Room", hp.px_to_cm([[724, 259], [1099, 259], [1099, 737], [724, 737]]))
```

## 5. Doors, windows and passages

Add them **after the rooms**, so doors know which way they open and windows know which side
is inside. The easiest way to place one is by the centre of its gap on the plan, in plan cm
(`at_cm`): the wall segment and the offset are found for you.

```python
c = hp.px_to_cm([[1012, 1253]])[0]               # the centre of the gap, read on the plan
hp.add_window("Outer walls", at_cm=c, width_cm=140, height_cm=130, sill_cm=85)
hp.add_door("Inner walls", at_cm=hp.px_to_cm([[640, 820]])[0], width_cm=90, opens_into="Bedroom")
hp.add_opening("Inner walls", at_cm=hp.px_to_cm([[700, 600]])[0], width_cm=100, height_cm=210,
               kind="passage")                    # an open passage: no door arc
```

- **Width:** measure the gap on the plan (`px_to_cm` of both edges).
- **Segment and offset by hand:** `offset_cm` runs from the segment's **first** point to the
  near edge, so on a segment drawn right to left the near edge is the right edge of the gap.
  `hp.locate_on_wall(wall, at_cm)` tells you the segment and how far along it a point is.
- See [recipe-doors.md](recipe-doors.md) and [recipe-windows.md](recipe-windows.md).

| Opening | Typical size |
|---|---|
| Interior door | 80–90 cm wide, 210 cm high |
| Front door | 100 cm wide (a double front door is not available yet: use one leaf) |
| Patio door, open passage | an opening 210 cm high |
| Window | sill 80–90 cm, height 120–140 cm |

Plans rarely show heights. Ask the person about the front door, the windows in the living
room and anything behind where the sofa or a desk will go.

## 6. Control measurement (do not skip)

Ask the person to measure **two walls** at home with a tape measure, preferably one in
each direction, and inside from wall to wall at floor level.

- **Model lengths:** `hp.size("<Room>")` gives the room's inside width and depth.
- **Within about 1% (5 cm on 5 m):** good. Say so.
- **More than that:**
  - If one direction is off, the plan is stretched. Calibrate on that direction instead
    and correct the other with the person's measurement. Explain this in plain words.
  - If both are off, the known length was probably measured between other points
    (outside or inside). Ask where they measured.

Write the result into the scene so it is not lost:

```python
import bpy
bpy.context.scene["hp_control_measurements"] = "Living room width 487.5 (model 487.5), depth 627.5 (model 621.4)"
result = {"saved": True}
```

## 7. Check against the plan

```python
result = hp.check_against_plan(r"C:\Users\...\My House\renders\check-plan.png")
```

The picture shows the model's walls in red over the plan, from above. Look at it yourself,
then show the person: every red wall should sit on a plan wall, and every gap on a door or
window. Fix what is off before you go on.

## 8. Cameras

```python
result = hp.create_all_room_cameras(); hp.create_plan_camera()
```

Tell the person to press **N** in the 3D view, open the **Home Planner** tab and click a
room under *Cameras*. Then ask if it looks like their home.
