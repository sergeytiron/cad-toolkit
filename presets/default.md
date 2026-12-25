# Default CAD redraw preset

Use this preset when no named preset is requested. A named preset in
`presets/<name>.md` overrides matching sections; sections it omits inherit
from this file. Explicit instructions in the user's request take precedence.

## Units and geometry

- Model units are millimetres (X right, Y up).
- Origin is the lower-left outside corner of the building/site.
- Use written dimensions as ground truth. Calibrate one uniform pixel-to-mm
  scale from two known extents or lines, then place geometry from the helper's
  `lines`/`bbox` coordinates.
- Straighten scan skew: walls are orthogonal and axis-aligned in model
  coordinates. Draw clean straight linework, not wobbly tracings.
- Snap unlabelled partitions and offsets to round values. Complete a cropped
  outer wall only when the dimension chain clearly determines it, and state
  the assumption.

## Engineering presentation

- All room/zone labels and notes are horizontal/upright. A 90° vertical label
  is allowed only for a narrow vertical strip where horizontal text genuinely
  does not fit. Never rotate text at arbitrary angles; never use italic or
  oblique text.
- Place each label clear of walls, furniture, dimensions, and other text.
  Center room labels in free interior space. If a tag or note does not fit,
  place it just outside the element with a short leader line.
- Use a consistent annotation hierarchy; do not vary letter heights or widths
  to imitate hand lettering. Room names are plain uppercase; preserve source
  wording.
- Drop sketch-only decorations and form boilerplate: hand underlines,
  hand-drawn ovals around labels, page headers/footers, `PROPERTY OWNER` or
  `PROPERTY ADDRESS` fields, blank form lines. Keep a source title only as a
  clean upright heading. Keep functional codes and notes (`W`, `D`, `DX`,
  `25 FT. TO P.L.`, etc.).
- Use simple orthogonal outlines and standard CAD symbols; no sketch shading,
  scribbles, or decorative marks.

## Layers and lineweights

Lineweights are paper millimetres and do not depend on model scale:

| Layer | Color | Lineweight | Use |
|---|---|---:|---|
| `WALL-EXT` | `#111111` | 0.50 mm | exterior walls |
| `WALL-INT` | `#111111` | 0.35 mm | interior walls |
| `PARTITION` | `#555555` | 0.15 mm | thin partitions (0.13-0.18 mm range) |
| `LABELS` | `#333333` | 0.20 mm | room names and notes (0.18-0.24 mm range) |
| `DIM` | `#333333` | 0.13 mm | dimensions |

Emit one concrete numeric lineweight per layer. Walls are drawn as individual
`line`/`pline` segments stopping at every opening; never draw through an
opening and erase it.

## Text

Text heights are chosen on paper and converted to model millimetres by
multiplying by the plot scale denominator `S` (`1:150` → `S = 150`). Defaults:

- Room labels and dimension numbers: `3 mm` on paper → `3 × S` model units.
- Notes: `2 mm` on paper → `2 × S` model units.
- Title: `4.5 mm` on paper → `4.5 × S` model units.

For example, at `1:150`: room labels and dimension numbers `450` mm, notes
`300` mm, title `675` mm in model units.

- Use the built-in upright stroke font (Latin and Cyrillic); keep `oblique: 0`.
- One `text` entity per line; embedded newlines are not split.
- Use `justify: "MC"` for room names and `"ML"` for left-aligned notes.
- The stroke font ignores `widthFactor` when plotting; control width with
  height.

## Dimensions

- Use `dimlinear` for numeric dimension chains; use plain `text` only for
  non-geometric notes.
- Keep dimension text horizontal: `DIMTIH: 1`, `DIMTOH: 1`.
- Dimension style values in model units use `S`, the plot scale denominator
  (`1:150` → `S = 150`): `DIMTXT:3×S, DIMASZ:2×S, DIMEXE:1.5×S, DIMEXO:0.8×S,
  DIMGAP:1×S, DIMDEC:0, DIMZIN:8, DIMTAD:1, DIMLUNIT:2, DIMSCALE:1, DIMTIH:1,
  DIMTOH:1`. At `1:150` that is `DIMTXT:450, DIMASZ:300, DIMEXE:225,
  DIMEXO:120, DIMGAP:150`.
- Place dimension chains `10 mm × S` outside the top/bottom walls and
  `7 mm × S` outside the left/right walls (at `1:150`: `1500` mm and `1050` mm);
  keep them clear of walls and labels.

## Sheet and deliverables

- Output files: put each version in its own folder `results/<input-name>-vN/`
  in the repository root, containing `<input-name>-vN.dxf`, `<input-name>-vN.pdf`,
  `<input-name>-vN.png`, and the retained `builder.py` (for example
  `results/office-plan-v1/office-plan-v1.dxf`). Increment `N` for each new
  conversion and keep earlier version folders; a fix updates its target folder
  in place. Never create unversioned current files or duplicates. Do not create
  extra files such as a README unless asked.
- Plot on A3 landscape by default at a true scale chosen to fit the extents
  (for a 60 × 24 m plan, 1:150 is a reasonable starting point). Use
  `"fit": false` and explicit `"scale"`; keep `lineweights` and
  `plotTransparency` on.
- Open CADCraft only if the user asks. If opened, fit the drawing with
  `zoom` + `e` and leave the process running.

## Verification checklist

- All walls, openings, and partitions are present and orthogonal.
- All labels are upright/horizontal (or justified 90°) and do not overlap
  walls, furniture, dimensions, or other text.
- Dimension values and chains are correct, readable, horizontal, and unclipped.
- No sketch decorations or form boilerplate remain.
- `cadcraft-cli info <input-name>-vN.dxf --compact` reports no skipped entities or
  read notes; `pdfcraft-cli info <input-name>-vN.pdf` reports the expected one-page
  paper size; the rendered PNG has been visually checked.
