# Recipe: pictures to send

The fast view (Solid or Material Preview) is for working. Render with Cycles only when the
person asks for it, because it takes a while.

## An order: "a picture of X from Y, every option, as JPG"

When the person orders pictures (*"a render towards the picture wall from the middle of the
room, every layout, 4:5"*), do it in three steps and show them each time.

**1. The camera.** Stand where a person would stand, at eye height, and aim at what they
want to see. `fit` is what must show; leave out anything that should only be cut at the edge.

```python
import bl_ext.user_default.home_planner.api as hp
cam = hp.create_view_camera("Picture wall", look_at=["Selector · Pictures"], stand_cm=(264, 775),
                            eye_cm=125, margin=0.12, options=list(range(1, 13)))
```

- The camera stays level and frames with lens shift, so walls and frames stay straight.
- It frames every option of a selector. If one option is much bigger (a test layout), pass
  `options` with the others, or the lens gets very wide.
- Aim for 20–35 mm (`lens_mm` in the result). Under 16 mm things stretch at the edges: stand
  further back.
- Check what is in the way before any render: `hp.check_view(cam["object"], [<what should
  show>])` gives the blockers (a sofa back, a ceiling lamp) and `hide_suggestion`. Standing
  further back and hiding them (`render_views(..., hide=[...])`) is what a photographer does.
  Ask the person before hiding something they might want in the picture.
- Work in the open Blender (MCP), not in background runs: trying cameras takes seconds there.
- A wide wall in a portrait frame leaves spare height. Most of it goes below, to the table
  and floor, so the picture is not a third ceiling (`room="below"`; `"even"` or `"above"`
  otherwise).
- `aspect` is (4, 5) by default (portrait, 1080 × 1350 for Instagram); (3, 2) is landscape.

**2. The light: a quick preview of each look.** Small pictures, few samples, one option:

```python
for look, fill in (("as_built", False), ("as_built", True), ("daylight", None), ("evening", None)):
    hp.render_views(cam["object"], r"...\renders\preview " + look + (" fill" if fill else ""),
                    size_px=(432, 540), samples=96, look=look, fill=fill)
```

- `as_built`: the file's own lights. `daylight`: sky and sun, lamps off. `evening`: dim blue
  sky, lamps on (a warm ceiling light if there are none).
- `fill=True` adds a big soft light behind the camera, like a photographer's softbox. It
  makes walls and pictures even and is never seen itself. On by default for daylight and
  evening.
- Exposure is measured on a small test render, so every look comes out bright enough.
  `exposure=0.5` fixes it instead.
- Put the previews side by side with `hp.contact_sheet(files, path)`, show them, and let the
  person choose.

**The best light: a real sky (HDRI).** A sky image lights the room the way the real sky does,
through the windows. To keep a sky in the file (the Materials view shows it too), use
`hp.set_sky("Day, light clouds", sun_from_deg=-15, sun_height_deg=22)`; two skies come with Home
Planner, `hp.skies()` lists them, and `hp.clear_sky()` goes back. The person can turn the sun
with the sliders in the panel's *Sky* section. For other skies, fetch a free one (CC0) once; ask the person before downloading. It
shows up in the panel's list:

```
python tools/fetch_polyhaven.py search skies --tag partly-cloudy
python tools/fetch_polyhaven.py hdri kloofendal_48d_partly_cloudy_puresky --res 2k
python tools/fetch_polyhaven.py texture beige_wall_001 --maps nor_gl rough --res 2k
```

```python
hp.add_wall_texture("Living room · Pigeon Blue", normal_map=r"...\beige_wall_001_nor_gl_2k.jpg",
                    roughness_map=r"...\beige_wall_001_rough_2k.jpg", strength=0.35)
hp.render_views(cam["object"], r"...\renders\hdri", look="hdri", hdri=r"...\kloofendal_..._2k.hdr",
                sun_azimuth_deg=-15, sun_elevation_deg=22, sun_energy=7, exposure=3.0, fill=False)
```

- `sun_azimuth_deg` turns the sky so the sun comes from there (0 = +x, 90 = +y). Point it
  through a window that is in or near the picture. `sun_energy` adds a sharp sun lamp on the
  same line; a low `sun_elevation_deg` (15–25) gives long patches on the floor and wall, a
  high sun is often stopped by roofs and eaves.
- Brighten the sun, not the sky (`hdri_strength` around 2). Shadows are what make a room
  look real: keep `fill` off.
- Lamps in the file stay on. Warm bulbs are about 2700 K (colour about (1, 0.7, 0.42)).
  Hiding a lamp shade that is in the way keeps its light.
- A bright lamp in the picture holds the measured exposure down. Then fix it
  (`exposure=2.5`–`3.5`) and compare two or three values side by side.
- Work like a photographer: lock the camera first, change one light at a time, and compare
  renders side by side.
- The wall texture changes only the surface, not the colour. 0.2–0.5 reads as painted
  plaster; `strength=0` takes it off again.

**3. The final pictures.** Every option of the selector, at full size:

```python
hp.render_views(cam["object"], r"...\renders\picture wall evening", selector="Selector · Pictures",
                look="evening", samples=256)
```

- Files are named `00 <option>.jpg`, `01 ...`, and `overview.jpg` has them all in order.
- About 40 seconds a picture at 1080 × 1350 on a gaming GPU. 13 options take about 9
  minutes: run it in the background and tell the person.
- The file's own lights, world, settings and chosen option are put back afterwards.
- Do not run two renders into the same folder at the same time.

## One quick picture

```python
result = hp.render(r"C:\...\renders\living-room.png", camera="Camera · Living Room", samples=64)
```

- `render` adds daylight (a sky and a sun) if the scene has no light.
  `hp.setup_lighting(sun_elevation_deg=25, sun_heading_deg=240)` gives evening light from
  the west.
- Keep samples at 32–64 for a preview and 128–256 for a final picture.

## Sending

Tell the person where the files are. If your chat can send files to their phone, send the
overview first and the single pictures they ask for. In Blender, the panel's *Render with
Cycles* button renders the active camera.
