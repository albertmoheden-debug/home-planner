# Recipe: real products with the maker's own 3D model

The way of working: find the real product, download the maker's 3D model to the person's
own computer, import it, check it against the product page, and flag anything that
differs. Use a size box with the product name only when there is no model.

## 1. Find the product

- Ask what they have or are thinking of buying. A product link is best.
- Open the product page and write down **width, depth and height** in cm.
  - IKEA lists "Bredd/Width", "Djup/Depth" and "Höjd/Height". Some products only have
    "Längd" or a diameter.
  - A missing value becomes 0, which means "not stated".

## 2. Download the model (personal use only)

Models go to the person's computer, by default `Documents\Home Planner\models`. **Never
put them in the repository or send them anywhere**: makers allow personal use only.

**IKEA:**

```
python tools/fetch_product.py ikea https://www.ikea.com/se/sv/p/...-00581918/
```

The answer gives `model_path`, and `measurements_cm` when IKEA's 3D data service answers.
That service often refuses requests from outside the page (401). The tool then takes the
model link that the public product page itself contains. In that case `measurements_cm`
is empty, so read width, depth and height from the product page.

**IKEA, when even that fails:** open the product page in a browser and look for a `.glb`
link in the page. Never work around a refusal with fake headers or someone else's
session.

**Other makers:**

```
python tools/fetch_product.py page https://maker.example/product/123
python tools/fetch_product.py page https://maker.example/product/123 --pick 0
```

**If no model exists:** go on without one. A labelled size box is placed instead. When the
piece matters for how the room looks (an heirloom, a cat tree, a homemade shelf), offer to
model it from a photo: [recipe-model-from-photo.md](recipe-model-from-photo.md).

## 3. Place it

```python
import bl_ext.user_default.home_planner.api as hp
result = hp.place_product("DYVLINGE swivel armchair", "Living Room", (63, 75, 68),
                          model_path=r"C:\Users\...\Documents\Home Planner\models\ikea_00581918.glb",
                          location_cm=(480, -500), rotation_deg=200,
                          source_url="https://www.ikea.com/se/sv/p/...")
```

What `place_product` does:

- Imports the model and **merges a multi-part model into one object**, using the
  playbook's method: each part is baked with its own transform, then joined, so look,
  materials and position are kept.
- Puts the origin at the bottom centre, places the product on the floor and locks it to
  the floor (it can move in X/Y and turn).
- Fixes obvious unit errors (a model in mm or m) and width/depth swaps, and says so.
- Compares the model with the product page and **flags any difference over 1 cm**
  (`status: model deviates`, with each axis in `flags`).
- Reuses the same mesh when the same product is placed again.

## 4. Deal with flags

- **`model ok`:** tell the person it matches the product page.
- **`model deviates`:** read the flag out loud in plain words, for example "IKEA says
  63 cm high but the model is 80.6 cm". Often the page measures something else (seat
  height, without legs). Check the product page again. Ask the person which to trust:
  keep the model, or place it again with `fit_to_size=True`.
- **`size box`:** say that no model was found and that the box has the right outer size.
- **`model from photo`:** built from simple parts after a photo. The size is exact when it was
  measured; the shape is approximate. Say so.
## 5. Check the space

Run `hp.collisions()` after placing. Run `hp.gap(a, b)` for passages; 80 cm or more is
comfortable to walk through.
