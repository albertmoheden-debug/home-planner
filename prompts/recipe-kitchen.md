# Recipe: a kitchen

A kitchen is a run of parametric cabinets along one wall segment: base cabinets, an
optional row of wall cabinets and a worktop. Change values; never model cabinets by hand.

```python
import bl_ext.user_default.home_planner.api as hp
result = hp.add_kitchen("Wall hall", 0, 0,
                        [(60, "Drawers"), (60, "Sink"), (60, "Dishwasher"), (60, "Oven"), 40],
                        wall_modules=[60, 60, 60, 60, 40], room="Living Room")
```

| Argument | Meaning |
|---|---|
| `offset_cm` | from the segment's first point to the start of the run |
| `modules` | base cabinets in order. A number is a cabinet with doors; `(60, "Drawers", 4)` gives the type and the number of doors (1–2) or drawers (1–4). |
| types | `Doors`, `Drawers`, `Sink`, `Oven`, `Dishwasher`, `Open` (wall cabinets: `Doors`, `Open`) |
| widths | standard: 20, 30, 40, 60, 80 cm (IKEA METOD and most makers) |
| `wall_modules`, `wall_offset_cm` | wall cabinets and where they start (default: with the base row) |
| `wall_bottom_cm` | floor to the underside of the wall cabinets (default 150) |
| `room` | needed when the wall has a room on both sides |
| sizes | `base_height_cm=80`, `base_depth_cm=60`, `wall_height_cm=80`, `wall_depth_cm=37` |

The worktop height is the base height plus the plinth plus the worktop, 91.8 cm by
default. Read `warnings` in the answer: it lists cabinets in front of windows and doors and
cabinets in a door's swing. Tell the person in plain words.

## Change the look (house styles)

```python
hp.set_style("Kitchen", front_style="Shaker", handle="Knob", front_material="MAT Sage green")
hp.set_style("Worktop", material="MAT Grey stone", thickness_cm=2)
```

| Style | Values |
|---|---|
| `Kitchen` (the cabinets) | `front_style` (`Flat`, `Shaker`), `handle` (`Bar`, `Knob`, `None`), `plinth_cm`, `front_material`, `carcass_material`, `handle_material`, `plinth_material`, `steel_material`, `glass_material` |
| `Worktop` | `thickness_cm`, `overhang_cm`, `material` |

Make the materials first with `create_material`. In the panel, the *Kitchen* section has
quick choices for the fronts and the worktop.

## Change one cabinet

```python
hp.set_part("Cabinet · Living Room · 3", width_cm=80)        # the cabinets after it move along
hp.set_part("Cabinet · Living Room · 3", type="Drawers", count=4)
hp.set_part("Cabinet · Living Room · 3", handle="None")       # this cabinet only (an own value)
result = hp.kitchen_info("Kitchen · Living Room")           # every module and its object
hp.remove_kitchen("Kitchen · Living Room")
```

To compare two kitchens, build each, then use variants
([recipe-variants-and-materials.md](recipe-variants-and-materials.md)) with the objects
from `kitchen_info`.

Furniture that stands in a kitchen collides with it (`kind: "fixture"`).
