# Recipe: the person's own pictures on the wall

Ask the person to photograph each picture as straight on as they can. One of these must
be in the photo:

- **an A4 sheet** taped flat on the wall next to it or on the glass (most accurate), or
- **a folding ruler or tape measure** held flat along the picture's edge, or
- nothing, if they can measure the frame with a tape measure and tell you width × height.

Then:

1. **Read the corners.** Open the photo and read the picture's four outer corners in
   pixels, in the order top-left, top-right, bottom-right, bottom-left (y downwards). Also
   read the A4 corners or two ruler marks with a known distance, such as the 0 and
   40 cm marks.
2. **Straighten it:**

   ```python
   import bl_ext.user_default.home_planner.api as hp
   result = hp.picture_from_photo(r"C:\...\photos\whales.jpg",
                                  frame_px=[[812, 640], [2240, 702], [2201, 1785], [790, 1720]],
                                  name="Yellow whales", room="Living Room",
                                  ruler_px=[[820, 1830], [2010, 1880]], ruler_cm=40)
   ```

   This saves `<photo> - straight.png` next to the photo and creates the picture in its
   real size, using `method` = A4 sheet, ruler and perspective, or measured. With a
   ruler, the picture's shape comes from the perspective. That works best when the photo
   is not cropped.
3. **Check the size.** Say the size out loud ("43 × 32.5 cm"). If the person knows the
   real size, compare. More than 1 cm off means: read the corners again, or use
   `frame_cm`.
4. **Hang it.** Put the back of the picture on the wall face (the front faces −Y at
   0°). Use `location_cm` for the centre and `rotation_deg` to turn it to the wall.
   Typical centre height is 145–155 cm. For a picture wall, make a variant per layout
   (see recipe-variants-and-materials).
