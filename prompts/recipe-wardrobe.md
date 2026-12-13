# Recipe: a wardrobe

A wardrobe is a run of parametric frames along one wall segment, with hinged doors on each
frame or sliding doors across the run. Change values; never model a wardrobe by hand.

```python
import bl_ext.user_default.home_planner.api as hp
result = hp.add_wardrobe("Wall bedroom-bathroom", 0, 125, [100, (50, "Shelves", 5), (100, "Drawers")],
                         doors="Sliding", room="Bedroom")
```

| Argument | Meaning |
|---|---|
| `offset_cm` | from the segment's first point to the start of the wardrobe |
| `modules` | frames in order. A number is a frame with a shelf and a clothes rail; `(50, "Shelves", 5)` gives the interior and the number of shelves. |
| interiors | `Rail`, `Shelves` (1–8), `Drawers` (three drawers with a rail above) |
| `doors` | `Hinged` (one door on frames up to 60 cm, two on wider ones), `Sliding` (panels across the run, 8 cm in front of the frames) or `None` |
| sizes | `height_cm=201` (or 236), `depth_cm=58` (or 35); standard widths 50, 75 and 100 cm (IKEA PAX) |
| `room` | needed when the wall has a room on both sides |

Read `warnings` in the answer. It lists a wardrobe that covers a door or window, or that
stands in a door's swing. Tell the person, for example: "the wardrobe would block the
bathroom door; shall I move it 120 cm along?"

## Change it

```python
hp.set_wardrobe("Wardrobe · Bedroom", doors="Hinged")       # the whole run: doors, height, depth, start
hp.set_part("Wardrobe · Bedroom · 2", width_cm=75)          # one frame: the frames after it move along
hp.set_part("Wardrobe · Bedroom · 2", interior="Shelves", shelves=6)
hp.set_part("Wardrobe · Bedroom", open_angle_deg=90)        # open hinged doors to look inside
hp.set_part("Sliding doors · Bedroom", open=0.5)            # slide the doors halfway
result = hp.wardrobe_info("Wardrobe · Bedroom")             # every frame and its object
hp.remove_wardrobe("Wardrobe · Bedroom")
```

## Look (house styles)

| Style | Values |
|---|---|
| `Wardrobes` (the frames and hinged doors) | `front_style` (`Flat`, `Shaker`), `handle` (`Bar`, `Knob`, `None`), `carcass_material`, `front_material`, `handle_material`, `rail_material` |
| `Sliding doors` | `panel_material` (for example a mirror material), `frame_material`, `frame_width_cm` |

To compare two wardrobes, build both and put each one's `objects` (from the answer) in a
variant option. Hidden wardrobes do not count in collision checks.
