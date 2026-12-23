# The lake

A second, separate version of the site, served at `/3d/`. It steps inside the lake footage from the
main page's hero: one lake, one day, with a heron leading the way.

Nothing here touches the main site. It only reads `../img/otc-*` for the photographs.

    3d/index.html, 3d/assets/   built files, served as they are by GitHub Pages
    3d/og.jpg                   social card, a still from the opening
    3d/app/                     source

## Working on it

    cd 3d/app
    npm install
    npm run dev      # rebuilds on save, serves the repository at http://localhost:8080/3d/
    npm run build    # writes 3d/index.html and 3d/assets/; commit the result

| File | What it holds |
| --- | --- |
| `index.html` | All of the words. They mirror the main page, so change both. |
| `src/journey.js` | Camera stops, and the light for each part of the day |
| `src/world.js` | Where everything stands |
| `src/materials.js` | Air, stone, water, sky, flame and lantern paper |
| `src/heron.js`, `src/sound.js` | The guide, and the synthesised sound |
| `src/main.js` | Scroll, interaction and the frame loop |

Every `<section>` is one stop. Adding one means adding a `stop(...)` in `journey.js` and moving the later ones along.

## Models

Everything is modelled in code with Blender, then baked, thinned and compressed. Only needed when a shape changes:

    pip install bpy numpy pillow
    npm run models                     # everything
    python3 blender/build.py tower     # one model, then: node blender/pack.js
    python3 blender/textures.py        # stone, water, noise, and the lantern photo sheet

`PHOTOS` in `src/main.js`, `shots` in `blender/textures.py` and the strip on the main page share one order.
The lettering is Anek Latin by Ek Type (SIL Open Font License).

## Fallbacks

No WebGL, or a failed download: the same page as plain text and photographs.
Reduced motion: the camera cuts between stops and the scene holds still.
Phones get lighter models, a smaller mirror and their own framing. Any device that runs slow gives up resolution.
