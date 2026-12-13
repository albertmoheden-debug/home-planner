# Recipe: compare options and materials

## Options (variants)

Use this when the person wants to compare layouts or alternatives, such as the current
wardrobe against two PAX options, or two sofa positions.

```python
import bl_ext.user_default.home_planner.api as hp
result = hp.create_selector("Wardrobes", "Bedroom", ["Current", "PAX sliding doors", "PAX hinged doors"])
# place or build each option's objects, then:
hp.add_to_option("Selector · Wardrobes · Bedroom", "Current", ["Old wardrobe · Bedroom"])
hp.add_to_option("Selector · Wardrobes · Bedroom", "PAX sliding doors", ["PAX 200 sliding · Bedroom"])
result = hp.set_variant("Selector · Wardrobes · Bedroom", "Current")
```

The person switches options in the panel, under *Variants*. Keep option names short:
they show in a dropdown.

## Materials per surface

Group the surfaces that should change together (all kitchen fronts, all floors in the
bedrooms). Leave handles, glass and appliances out.

```python
hp.create_material("Oak veneer", "#b48a5a", roughness=0.5)
hp.create_material("Warm white", "#efece4", roughness=0.4)
result = hp.create_surface("Fronts", "Kitchen", ["Cabinet 60 · Kitchen", "Cabinet 80 · Kitchen"],
                           ["MAT Oak veneer", "MAT Warm white"])
```

The person picks a material in the panel, under *Materials*. For a real wood or stone
texture, use free CC0 sources such as Poly Haven or ambientCG. Download the texture to the
person's computer, build the material, then `hp.add_surface_option(surface, "MAT ...")`.
