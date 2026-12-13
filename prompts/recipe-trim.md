# Recipe: skirting and ceiling trim

Skirting (golvlist) and ceiling trim (taklist) are parametric. They follow each room's
walls and stop at door openings and their architraves. When a door or opening is added,
moved or resized, the trim follows by itself.

```python
import bl_ext.user_default.home_planner.api as hp
result = hp.add_skirting()                 # every room that has no skirting yet
result = hp.add_skirting("Bedroom")        # one room
result = hp.add_ceiling_trim("Living Room")
```

Add trim **after the doors**. It works on rooms built with `add_room` and on adopted houses.
In an adopted house it does not know the hand-built doors, so it runs past them; tell
the person.

| Argument | Meaning |
|---|---|
| `room` | the room; without it, every room that has none yet |
| `ceiling_cm` | ceiling trim only: the room height (default: the height of the walls) |

## Change the look (house style)

There are two styles from the start: `Skirting` (flat, 7 × 1.2 cm) and `Ceiling trim`
(stepped, 4.5 × 2 cm).

```python
result = hp.set_style("Skirting", profile="Rounded", height_cm=9)
```

| Value | Meaning |
|---|---|
| `profile` | `Flat`, `Stepped` or `Rounded` (the top edge, or the bottom edge for ceiling trim) |
| `height_cm`, `thickness_cm` | the size of the profile |
| `material` | the name of a `MAT …` material, for example to paint it like the walls |

## Change one room's trim

```python
hp.set_part("Skirting · Bathroom", height_cm=12)        # this room only (an own value)
hp.set_part("Ceiling trim · Living Room", ceiling_cm=250)
hp.reset_part("Skirting · Bathroom")                    # follow the house style again
result = hp.trim_info("Skirting · Bathroom")            # pieces and length in cm
```

`trim_info` gives the length, which is handy for a shopping list. Add about 10 % for
cutting.
