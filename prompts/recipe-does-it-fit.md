# Recipe: does it fit?

Always answer with numbers from the model, never by eye.

1. **Read the room.** `hp.describe()` lists rooms and products, and `hp.wall_info("Outer
   walls")` gives wall lengths per segment.
2. **Place the thing in the model** (see recipe-real-products), as a size box if needed.
3. **Check it:**
   - `hp.collisions("<name>")`: does it hit a wall or other furniture, and by how much?
   - `hp.gap("<a>", "<b>")`: the free floor distance between two things.
   - `hp.distance([x, y, z], [x, y, z])`: between two points in cm.
   - `hp.size("<name>")`: the real size of something already in the model.
4. **Answer** like this: "It fits. 12 cm left on the left side and 76 cm in front of the
   wardrobe, which is enough to open the doors (they need 60 cm)."
5. **If it does not fit,** try one alternative position with `hp.move_furniture(...)`
   (blocked moves are undone automatically). Show the person with a camera.

Rules of thumb you can mention:

| Space | Comfortable |
|---|---|
| Walkway | 80 cm, at least 60 cm |
| In front of a wardrobe with doors | door width + 10 cm |
| Around a dining table | 90 cm behind each chair |
| Bed | 60 cm along at least one long side |
