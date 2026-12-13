# Recipe: colours, wallpaper and the surfaces of each room

Every room has a floor, walls and (when the house has ceilings) a ceiling. The house has a
default for each, and every room can have its own. Walls are painted on the room's side
only, so a wall between two rooms can have two colours.

## 1. Make the colour

Ask the person what they have, in this order of exactness:

| They have | Do | Exact? |
|---|---|---|
| a hex or RGB code (from a paint maker's website) | `hp.create_color("Kitchen white", hex="#ece8df")` or `rgb=(236, 232, 223)` | yes |
| an NCS code (on the paint tin or the colour card) | `hp.create_color("Hall grey", ncs="NCS S 2005-Y20R")` | approximate |
| a description ("warm grey, a bit green") | pick a hex yourself; `create_color(..., hex="#b7b5a6", approximate=True, source="description: warm grey, a bit green")` | approximate |
| a photo of the wall or a sample | read the colour from a lit, unshadowed part; `approximate=True, source="photo: ..."` | approximate |

NCS is defined by printed samples, so the formula is only close. Say so when you show the
result: "the green is converted from the NCS code; check it against the paint sample". The
panel shows *Approximate colour* for these. The same label again updates the colour.

## 2. Wallpaper from a photo

1. Ask for a straight-on photo of the wallpaper with a folding rule or an A4 sheet flat on
   it, covering at least one whole pattern repeat. The repeat is often printed on the roll
   label (for example "53 cm, repeat 64 cm").
2. Find the four corners of one repeat (or a measured piece) in the photo, in pixels: top
   left, top right, bottom right, bottom left.
3. Straighten and measure it:

   ```python
   s = hp.straighten_photo(r"C:\...\wallpaper.jpg", corners_px, a4_px=a4_corners)   # or ruler_px + ruler_cm, or frame_cm
   hp.create_wallpaper("Birds", s["image"], repeat_width_cm=s["size_cm"][0], repeat_height_cm=s["size_cm"][1])
   ```

The wallpaper is projected from the sides at its real size, so it needs no UV maps.

## 3. Put it on the room

```python
hp.set_room_surface("floor", "MAT Oak floor")                            # the whole house
hp.set_room_surface("floor", "MAT Grey stone floor", room="Bathroom")    # one room
hp.set_room_surface("walls", "MAT Hall grey", room="Hall")
hp.set_room_surface("ceiling", "MAT Ceiling white")                      # where the house has ceilings
hp.set_room_surface("walls", None, room="Hall")                          # follow the house again
hp.set_room_surface("walls", None)                                       # back to how it was built
result = hp.room_surfaces()          # every room: material, where it comes from, approximate or not
```

- Rooms come from the floors (`add_room`, or floors adopted with `adopt_house`).
- Walls: Home Planner walls, and the walls passed to `adopt_house(walls=...)`. Things passed
  as `fixed` (a kitchen, a stove) are never painted.
- Ceilings: objects in a collection `Innertak · <Room>` or `Ceiling · <Room>`; only faces
  that face down are painted.
- Doors and new openings rebuild a wall; its paint follows by itself.

In the panel, *Materials* has *Whole house* and a room picker with *Floor*, *Walls* and
*Ceiling*. To compare two colours for one room, make both and switch in the panel.
