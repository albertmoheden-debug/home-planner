# Recipe: a house that was already built by hand

Use this when the person already has a Blender file of their home, made without Home
Planner (or by an AI before it existed). `adopt_house` teaches the commands about it. It
only adds `hp_` tags (and floor locks on furniture): nothing is renamed, moved or deleted,
and `remove_adoption()` takes the tags away again.

1. **Look first.** Read the file's structure with Blender MCP's `get_objects_summary`, or
   with `hp.describe()`. Find:
   - **floors**, one per room, best named `<Golv/Floor> · <Room>`
   - **walls**, usually a collection
   - **fixed things** that furniture must not stand in, such as a hand-built kitchen, a
     stove or a shower: pass them as `fixed=[...]`. They block furniture but are not painted
     with the walls. Do not pass whole `Fast inredning` collections: their skirting would
     make every piece against a wall collide.
   - **furniture collections**, such as `Möbler · Vardagsrum`. Not `Fast inredning`,
     door frames, skirting boards or windows: those are not movable furniture.
2. **Dry run** (changes nothing):

   ```python
   import bl_ext.user_default.home_planner.api as hp
   result = hp.adopt_house(floors=["Golv"], walls=["Väggar"], furniture=["Möbler · Vardagsrum"],
                            fixed=["Befintligt kök"])
   ```

   Read the answer with the person:
   - **`rooms`:** the rooms found.
   - **`skipped`:** floors whose name did not give a room. Add those by passing the object
     and renaming nothing. Or pass more prefixes, for example
     `floor_prefixes=("Golv", "Floor", "Trädäck")` for a deck called `Trädäck · Uteplats`.
   - **`furniture`:** each piece with its room and a `flag`. The room comes from the nearest collection,
     going up, whose name is or ends in a room (`Möbler · Vardagsrum`). A sub-collection like
     `Denon Home · ljud` is skipped, because "ljud" is not a room.
   - **A `flag` about the origin:** the piece's origin is far from the piece itself. Moves
     still work with `dx_cm`/`dy_cm`, but absolute positions will look wrong. Offer to set
     the origin to the bottom centre in Blender: select the piece, then Object > Set
     Origin.
3. **Apply:** run `hp.backup("before adopt")`, then the same call with `apply=True`.
4. **Check:** run `hp.collisions()`.
   - The walls are tested against their real mesh, so doors and windows are holes.
   - Things under 2 cm high (rugs) never block.
   - Groups (an empty with parts, such as a dining set) are tested part by part.
   - If something collides that the person says is fine (chairs pushed under a table, a
     plant on a shelf), set `hp_allow_overlap` on it.
5. **Cameras and the panel:** `hp.create_room_camera("<Room>")` works for adopted rooms.
   The panel shows the rooms under *Show and Hide*. Existing selectors (an empty with an
   integer property with named items, such as `Layout`) work as they are.
