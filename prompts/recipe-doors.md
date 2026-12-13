# Recipe: doors

Doors are parametric. Change values; never model a door by hand.

```python
import bl_ext.user_default.home_planner.api as hp
# a door in segment 0 of a wall, 480 cm from the segment's start, opening into the bedroom
result = hp.add_door("Wall living room-bedroom", 0, 480, width_cm=90, height_cm=210,
                     opens_into="Bedroom", hinge="left")
```

| Argument | Meaning |
|---|---|
| `hinge` | `left` or `right`, as seen standing in the room the door opens into |
| `opens_into` | the room the door swings into. Without it, the door opens to the left side of the wall as drawn. |
| standard sizes | 80, 90 or 100 cm wide and 210 cm high (Swedish M8, M9, M10 × M21) |

## Change the look of all doors at once (house style)

```python
result = hp.set_style("Interior doors", style="Panels", panels=2, architrave_width_cm=7)
```

Values you can set:

| Value | Meaning |
|---|---|
| `style` | `Flat`, `Panels` or `Glass` |
| `panels` | number of panels, 1–6 |
| `frame_width_cm` | the frame |
| `architrave_width_cm`, `architrave_thickness_cm` | the architrave |
| `leaf_thickness_cm` | the door leaf |
| `handle_height_cm` | handle height |
| `frame_material`, `leaf_material`, `glass_material`, `handle_material` | names of `MAT …` materials |

The front door usually gets a style of its own:
`set_style("Front door", leaf_material="MAT Front door green")`, then
`add_door(..., house_style="Front door")`.

## Change one door

```python
hp.set_part("Door · Bedroom", width_cm=80)          # the wall opening changes too
hp.set_part("Door · Bedroom", style="Glass")        # this door only (an own value)
hp.set_part("Door · Bedroom", flip_hinge=True)      # or flip_swing=True, open_angle_deg=90
hp.reset_part("Door · Bedroom")                     # follow the house style again
result = hp.door_info("Door · Bedroom")
```

## Does furniture block the door?

`hp.collisions()` includes each door's swing area (90°) as `kind: "door swing"`. Rugs and
other flat things do not count. Tell the person in numbers, for example: "the dresser
reaches 25 cm into the bedroom door's swing".

## Open a door someone modelled

Hand-built leaves (an adopted house's doors, wardrobe doors) have no Open input. Use:

```python
hp.leaf_info("Wardrobe door 1")       # hinge or slide, hinge edge, swing, how far open
hp.open_leaf("Wardrobe door 1", 1)    # 0 closed … 1 open; hinge="right", swing=-1, kind="slide", max_deg=110
```

A knob or handle named `<leaf> · knob` (or `· knopp`, `· handle`) sets the defaults: the hinge is
on the other edge and the door opens towards the knob's face. Closing (0) puts it back exactly.

## After the person edits a door in Blender

Run `hp.check()`. If a door no longer matches its wall opening, ask which they meant:

- `check(fix="door")` keeps the door's new size and resizes the opening.
- `check(fix="wall")` puts the door back to the opening.
