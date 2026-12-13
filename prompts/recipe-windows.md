# Recipe: windows

Windows are parametric, like doors. Change values; never model a window by hand.

```python
import bl_ext.user_default.home_planner.api as hp
# a window in segment 1 of the outer walls, 80 cm from the segment's start
result = hp.add_window("Outer walls", 1, 80, width_cm=140, height_cm=130, sill_cm=85)
```

| Argument | Meaning |
|---|---|
| `sill_cm` | from the floor to the bottom of the opening |
| `inside` | the room the window belongs to. Without it, the room on either side of the wall is found by itself. The window board goes inside and the sill (bleck) outside. |
| standard sizes | sill 80–90 cm, height 120–140 cm; bathrooms often 60 × 60 cm with a sill of 150 cm |

Add windows **after the rooms**, so they know which side is inside.

## Change the look of all windows at once (house style)

```python
result = hp.set_style("Windows", casements=2, horizontal_bars=1)
```

Values you can set:

| Value | Meaning |
|---|---|
| `casements` | opening parts side by side, 1–3. The left half is hinged on the left and the right half on the right. |
| `vertical_bars`, `horizontal_bars` | glazing bars (spröjs) per casement, 0–6 |
| `frame_width_cm`, `frame_depth_cm` | the frame (karm) |
| `casement_width_cm` | the casement's own frame (båge) |
| `inset_cm` | how far the frame sits in from the outside face of the wall |
| `window_board`, `board_overhang_cm` | the window board inside (on or off) and how far it reaches past the wall |
| `frame_material`, `glass_material`, `board_material`, `sill_material` | names of `MAT …` materials |

A house style of their own suits windows that differ, such as a small bathroom window:
`set_style("Bathroom window", kind="window", casements=1)`, then
`add_window(..., house_style="Bathroom window")`. Pass `kind="window"` when the name does
not contain the word "window".

## Change one window

```python
hp.set_part("Window · Bedroom", width_cm=120, sill_cm=80)   # the wall opening changes too
hp.set_part("Window · Bedroom", casements=1)                # this window only (an own value)
hp.set_part("Window · Bedroom", open_angle_deg=60)          # casements open outwards
hp.set_part("Window · Bedroom", flip_inside=True)           # board and sill on the other side
hp.reset_part("Window · Bedroom")                           # follow the house style again
result = hp.window_info("Window · Bedroom")
```

## After the person edits a window in Blender

Run `hp.check()`. It covers doors and windows. If a window no longer matches its wall
opening, ask which they meant:

- `check(fix="part")` keeps the window's new size and resizes the opening.
- `check(fix="wall")` puts the window back to the opening.
