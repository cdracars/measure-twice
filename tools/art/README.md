# Workshop printer: saved direction

Cody accepted this as a starting point to riff on later on 2026-12-11.
It replaces the rejected hand-drawn perspective sketch. It is an illustrative
printer model, not a manufacturing design or an exact commercial machine.

- `checkpoint-printer-v1.blend`: editable Blender 4.3 scene, modeled geometry,
  materials, camera and lights. Open directly in Blender to continue the design.
- `render_checkpoint_printer.py`: reproduces the scene without external assets.
- `../../try/assets/checkpoint-printer-v1.webp`: transparent 1100 x 1100 web render,
  63,760 bytes. The page can use the same asset in both themes.

The frame, bed and guide rails use shared 3D coordinates. Camera projection is
orthographic; lighting is Cycles, 48 samples with denoising and transparent film.
The blue/graphite structure, amber filament, mounted controls, lead screws and
supported spool provide a grounded base for further art direction.

To regenerate, run Blender 4.3 with an output path in a scratch directory:

```sh
blender --background --python tools/art/render_checkpoint_printer.py -- /tmp/measure-twice/printer.png
```

The script also saves an editable `.blend` beside the PNG. The checked-in WebP
was converted with Pillow, quality 92 and method 6, retaining transparency.
No generated intermediate files need to be committed for another render.

## Current status

The render was visually inspected. The earlier SVG printer was rejected and
removed. Cody then explicitly asked to save this model for later refinement
**and use it now**. The checkpoint layout uses the render, illustrated test
slips and review icons. Publication is recorded in PR #8 separately from merging.

The 16 mission/theme/checkpoint model tests, Python lint/format and JavaScript
syntax checks pass. The final raster layout was inspected in the real T3 browser
at desktop 1280 x 900 and mobile 360 x 800 in light and dark modes. The image
loaded at its native 1100-pixel size, no horizontal page overflow occurred, both
existing test slips reflected the actual results, and partial notes downloaded.
No participant sessions have occurred and no engagement improvement is claimed.
