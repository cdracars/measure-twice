# Workshop graphics and themes, 2026-12-11

Cody requested mixed raster/vector graphics, Codex + Claude implementation,
light/dark modes, and a Gemini usability pass. This extends opening-mission
candidate `63511c3904634b8a71f2c5d0b411e0ae4faccc82`; existing course stubs,
tests, guide keys and progress remain unchanged.

## Art direction and asset manifest

The header uses a tactile maker-workshop illustration to establish place.
Live inventory stays in SVG and text; the raster contains no inventory readings.
Blue-gray metal, navy enamel and amber filament connect the two media. Text is
never baked into the image. The decorative image has empty alt text; the
actual spool has an updated accessible title, state label and numeric result.

| Asset | Role and provenance | Validation |
| --- | --- | --- |
| `try/assets/workshop-v1.webp` | Original built-in image_gen raster; optimized without changing content from RGBA 1536×1024 to 900×600 WebP | Alpha preserved; 108,094 bytes; inspected on light and dark backgrounds |
| Inline SVG in `try/index.html` | Existing live spool, with new mechanical face details and vector status marker | Quantity, geometry, accessible label and status driven by actual job/suite state |
| `try/style.css` | Theme tokens for surfaces, typography, fields, focus, success/failure and SVG | Both themes inspected; transparent artwork framing |
| `try/theme.js` | Blocking external head script, before CSS, respecting existing CSP | OS default; explicit override; no course-storage access |
| `try/theme.test.js` | Browser-surface VM checks | First paint, saved/unknown preferences, OS changes, blocked storage and unrelated keys |

Image generation used the built-in tool, not an API/CLI generation path.
Pillow was used only for resizing/format optimization with alpha retained;
there is no new application dependency. The generated original is retained
in the image tool's default store. The maintained web asset is in this repo.

## Final generation prompt

```text
Use case: stylized-concept. Asset type: transparent raster illustration for the header of Measure Twice, an adult programming-learning workshop. Create a beautifully crafted miniature maker-workshop diorama, viewed from an elevated three-quarter isometric angle, isolated on a genuinely transparent background. Main subject: a compact open-frame desktop 3D printer standing on a blue-gray metal workbench, with an amber printed bracket on the printer bed. A few precise, plausible workshop details: a digital caliper resting on the bench, small drawers, restrained pegboard with two tools, tidy cabling. No loose spools or filament inventory gauges, because inventory is shown separately by an interactive vector. Rich but restrained tactile materials: brushed metal, matte navy enamel, subtle wood grain; blue-gray, muted teal, amber accents. Warm practical work light, soft dimensional shadows, charming careful editorial illustration with realistic mechanical coherence, not plastic toy clip-art, no excessive tiny clutter. Compact landscape composition suitable for a 380x230 CSS-pixel header; entire diorama in frame, little transparent margin. All highlights and object edges readable on both a very pale blue page and deep navy page. No people, letters, logos, text, numbers, interface, watermarks, gradients used as an external background, or surrounding rectangular scenery. Output transparency must be preserved.
```

## Theme behavior

The System choice follows the OS. Explicit Light/Dark saves only
`measure-twice-theme`; System removes only that key. Storage access is guarded.
Selecting a theme does not reset the current mission; replay resets the mission
while preserving the theme choice. Without JavaScript, the page stays light.

## Crew and usability review

Codex integrated the generated raster and vector state treatment. Claude Sonnet
implemented the token palette and theme behavior/tests. The requested Gemini
Neon seat resolved to `gemini-4-neon-medium` and ran the actual local browser
journey in Light/Dark at 1280×900 and 360×800.

Gemini observed a pale-backed image in dark mode, old job values on transitions,
an unshown exact-fit case until rerun, a green scene beside a failing suite,
mobile header wrapping, small disclosure targets and competing primary buttons.
Corrections:

- Transparent framing in both themes; no pale pasted-in rectangle.
- Fresh job quantities and neutral pending status on transfer entry and retry.
- Four explicitly pending repair rows before a run, including Exact fit.
- The first failing case is shown in the scene, with a failing suite marker.
- A compact single-row mobile header, 44px disclosure/brand targets, wrapped
  mobile code and secondary styling for rerun buttons after success.
- A shorter first-decision layout, retaining readable type and the illustration.

The parent reran the specific failures in the real T3 browser after correction:
repair entered as four unrun cases; strict > showed Exact fit failing at 80/80;
transfer entry showed 45/60 before running; wrong transfer changed both text
and scene to 90/40; correct prediction reached the ending with 50 g.
Light/Dark switching preserved mission state, Light survived reload, and System
matched the actual dark OS preference while removing the override.

## Evidence and limits

![Light desktop](evidence/graphics-light.png)

![Dark desktop](evidence/graphics-dark.png)

![Dark mobile](evidence/graphics-mobile.png)

Eleven mission/theme tests pass. JavaScript syntax and diff checks pass.
Full repository CI and hosted-artifact identity are recorded in the PR after
publication. The Gemini review was performed before the corrections; the
parent verified corrections, not an independent second Gemini review.
Gemini observed live OS switching and reported no dark text contrast failures;
this is not a complete accessibility, Safari/Firefox or physical-device audit.
No claim about measured learner engagement or mastery is made.

