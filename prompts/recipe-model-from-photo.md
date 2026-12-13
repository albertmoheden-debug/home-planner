# Recipe: model a piece of furniture from a photo

For things with no maker's 3D model where a size box is not enough: an heirloom, a cat tree,
a homemade shelf, a second-hand armchair. You build it from simple parts after the photo.
The **size is exact** (measured); the **shape is approximate**. Say both to the person.

## 1. Get the photo and the sizes

- Ask for one or two photos: straight from the front and from the front left (three
  quarters). Save them in the house folder's `photos\`. They stay private.
- Ask for **width, depth and height** measured with a tape measure, outside to outside.
  Ask for one or two inner sizes that matter too (seat height, shelf heights).
- **No tape measure at hand:** ask for a photo with a folding rule or an A4 sheet held
  against the front of the piece, and read the sizes from it. They are only right in the
  plane of the ruler, so say they are approximate and ask for a real measurement before
  anything has to fit.

```python
import bl_ext.user_default.home_planner.api as hp
result = hp.size_from_photo([[412, 980], [1188, 980]], 100,     # the rule's ends, 100 cm apart
                            {"width": [[300, 1010], [1530, 1010]], "height": [[300, 1010], [300, 140]]})
```

## 2. Start the draft and pick the materials

Look at the photo and pick the colours yourself. A colour from a photo is approximate.

```python
hp.start_photo_model("Cat tree", photo_path=r"C:\...\My House\photos\cat tree.jpg", size_cm=(89, 60, 166))
ply = hp.photo_material("Cat tree plywood", "wood", hex="#b48a5c")
wood = hp.photo_material("Cat tree branches", "wood", hex="#9a7b55", grain_axis="z")
rope = hp.photo_material("Cat tree sisal", "fabric", hex="#cfc3a6", pattern_cm=0.8)
```

Kinds: `wood` (grain along `grain_axis`: `x` for boards seen from the front, `z` for legs and
posts), `fabric`, `leather`, `metal` and `plain`.

## 3. Build it from parts

Coordinates are cm in the piece's own frame: **X** is the width (centred on 0), **Y** the
depth (the front faces **-Y**) and **Z** the height from the floor. `at_cm` is the centre
of a part's bottom. Work from the floor up, one part per thing you can see.

| Part | For | Call |
|---|---|---|
| box | frames, plinths, carcasses, blocks | `part_box(model, name, (w, d, h), at_cm, material, bevel_cm=0.2, rotation_deg=0)` |
| board | shelves, tops, seats, platforms; doors and fronts with `rotation_deg=(90, 0, 0)` | `part_board(model, name, w, d, thickness, at_cm, material, corner_radius_cm=0, shape="rect" or "oval")` |
| cushion | seat and back cushions, poufs, mattresses | `part_cushion(model, name, (w, d, h), at_cm, material, softness=0.5)` |
| post | legs, poles, rods, trunks (absolute end points) | `part_post(model, name, from_cm, to_cm, width_cm, material, width_to_cm=None, square=False)` |
| tube | bent frames, lamp arms, handles, branches | `part_tube(model, name, points_cm, width_cm, material, smooth=True)` |
| lathe | turned and round things from a profile | `part_lathe(model, name, [(radius, height), ...], at_cm, material)` |
| bowl | bowls, pots, lamp shades | `part_bowl(model, name, diameter, height, at_cm, material, shape="bowl", "pot" or "shade")` |

```python
hp.part_board("Cat tree", "Base", 70, 60, 2.5, (0, 0, 0), ply, corner_radius_cm=5)
hp.part_tube("Cat tree", "Trunk", [(0, 1, 2.5), (-1, 1, 47), (-2, 0, 69), (6, 1, 99), (21, 2, 164)], 9, wood,
             width_to_cm=5)
hp.part_board("Cat tree", "Platform 1", 50, 33, 1.8, (1, 4, 47), ply, shape="oval")
```

- A part with the same name replaces the old one, so you can adjust it. `remove_part`
  removes one; `photo_model_info` lists the parts and the size so far.
- Keep it simple: what is seen from a normal distance. Ten to forty parts is typical.
- Parts may touch or overlap a little; the result is one object.

## 4. Check it against the photo

```python
hp.fit_group_to_size("Cat tree")      # exactly the measured size
result = hp.compare_with_photo("Cat tree", r"C:\...\My House\renders\cat tree check.png",
                               view="three_quarter")
```

The picture shows the photo on the left and the model on the right, seen from roughly the
same place (`front`, `three_quarter` from the front left, `three_quarter_right`, `side`,
`side_right`, `top`). Look at it yourself first: proportions, number of shelves, legs,
where things sit. Fix the parts, then show the person. `fit_group_to_size` warns when it had
to scale more than 15 %: the parts were then far from the photo's proportions.

## 5. Put it in the room

```python
result = hp.finish_photo_model("Cat tree", room="Living Room", location_cm=(612, 35), rotation_deg=180)
```

The parts are joined into one object, scaled exactly to the measured size and placed as a
product with status `model from photo`. It moves, turns and collides like any product
(see [recipe-does-it-fit.md](recipe-does-it-fit.md)). Pass `keep_draft=True` to keep the parts
hidden in *Work in Progress* if the person may want changes; finish again afterwards and
remove the old object.

Tell the person what is measured and what is guessed, for example: *"It is exactly 89 × 60 ×
166 cm as you measured. The branches and platform shapes are estimated from the photo."*
