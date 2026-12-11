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
removed. The current checkpoint layout includes the render, illustrated test
slips and review icons; these page changes are a **saved draft**, not a new live
release. The live pilot remains the previously verified `5d24783` Pages export.

The 16 mission/theme/checkpoint model tests, Python lint/format and JavaScript
syntax checks pass. A complete browser pass of the final raster layout in light,
dark and mobile remains pending. Do that before publishing the visual revision.
No participant sessions have occurred and no engagement improvement is claimed.
