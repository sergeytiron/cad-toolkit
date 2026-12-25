# cadcraft-cli / pdfcraft-cli quick reference

Tested with CADCraft 0.22.1 and PdfCraft 0.23.2. `cadcraft-cli commands --compact` is the
authoritative catalog on the machine. This file caches syntax and pitfalls; numeric
drawing values (layers, lineweights, text sizes, dimensions, scales) come from the
loaded `presets/<name>.md`, not from the illustrative values below.

## Building a drawing

```bash
cadcraft-cli run --metric \
  --cmd 'units {"insunits":4,"lunits":2,"luprec":0}' \
  --cmd 'layer.new {"name":"WALL-EXT","color":"#111111","lineweight":0.5}' \
  --cmd 'layer.new {"name":"WALL-INT","color":"#111111","lineweight":0.35}' \
  --cmd 'layer.new {"name":"PARTITION","color":"#555555","lineweight":0.15}' \
  --cmd 'layer.new {"name":"LABELS","color":"#333333","lineweight":0.20}' \
  --cmd 'layer.new {"name":"DIM","color":"#333333","lineweight":0.13}' \
  --cmd 'style {"name":"TECH","height":0,"widthFactor":1.0}' \
  --cmd 'style {"name":"PLAN","height":0,"widthFactor":1.0,"oblique":0}' \
  --cmd 'style.current {"name":"TECH"}' \
  --cmd 'layer.current {"name":"WALL-EXT"}' \
  --cmd 'line {"points":[[0,0],[7000,0]]}' \
  --cmd 'rectang {"p1":[0,0],"p2":[60000,24000]}' \
  --save out.dxf
```

- Each `--cmd` is one argument: `id {json}`. For ids starting with `-` use the single-argument equals form `--cmd='-dimstyle {"option":"list"}'`; `-dimstyle` manages named styles, while dimension variables are set with `dimstyle { ... }`.
- `{last}` in a later command is replaced by the previous returned handle (e.g. draw a rectangle, then hatch it).
- Use `--script-file file.scr` only for plain command-line text; JSON `--cmd` is safer for Cyrillic and nested parameters.
- Colors accept `"#RRGGBB"`, `"r,g,b"`, names, or 1..255. Dark RGB colors show on the white model canvas.
- Lineweights are paper millimetres; take the layer/lineweight table from the loaded preset.
- Layers: `layer.new`, `layer.current`; changing layer only affects following objects.
- Built-in `CADCraft Stroke` font renders Latin and Cyrillic (no TTF install needed). `style` with no `font` uses it. Keep `oblique` at 0 and labels horizontal for clean engineering output. CADCraft 0.22.1 ignores `widthFactor` when plotting the stroke font — match label widths with `height` instead.
- `text` is single-line; use separate `text` calls for multiple lines. `justify`: `L C R M TL TC TR ML MC MR BL BC BR`. `at` is the insertion point governed by justification (`MC` = middle center, `ML` = middle left).
- `dimstyle` takes model-unit values (`DIMTXT`, `DIMASZ`/`DIMTSZ`, `DIMEXE`, `DIMEXO`, `DIMGAP`, `DIMDEC`, `DIMZIN`, `DIMTAD`, `DIMLUNIT`, `DIMSCALE`, `DIMTIH`, `DIMTOH`) from the loaded preset.
- Use metric paper names from the preset (for example `A3`, `A4`).
- Always start with `cadcraft-cli run --metric` and the preset's metric `units` command before drawing.
- `dimlinear {"p1":[0,24000],"p2":[24000,24000],"at":[12000,25200]}`: p1/p2 are measured points, `at` is any point on the dimension line. Omit `rotation` for horizontal/vertical inferred from `at`; dimension text orientation follows `DIMTIH`/`DIMTOH`.
- Save with `--save out.dxf` on the `cadcraft-cli run` command. `out.*` names in
  this reference are illustrative only; real deliverables always use the
  versioned `results/<input-name>-vN/` layout from the loaded preset and skill.

## Export and checks

```bash
cadcraft-cli info out.dxf --compact              # counts, extents, skipped, readNotes
cadcraft-cli run out.dxf --cmd 'exportpdf {"path":"out.pdf","layout":"Model","paper":"A3","landscape":true,"fit":false,"scale":"1:150","center":true,"lineweights":true,"plotTransparency":true}'
pdfcraft-cli info out.pdf                         # pages and page size
pdfcraft-cli render out.pdf --page 1 --dpi 150 --out out.png
```

The `exportpdf` line above is a syntax example; choose `paper` and `scale` from
the loaded preset. `out.*` outputs are illustrative; publish only to
`results/<input-name>-vN/`.

- `cadcraft-cli convert out.dxf out.png` uses CADCraft's dark canvas; use the PDF → PNG path via `pdfcraft-cli render` for a white-background preview matching print.
- To fit the drawing in the CADCraft GUI, focus its command line and type `zoom` Enter, `e` Enter.

## PDF input inspection

```bash
pdfcraft-cli info input.pdf
pdfcraft-cli text input.pdf                       # empty output means scanned pages
pdfcraft-cli render input.pdf --page 1 --dpi 180 --out page.png
pdfcraft-cli edit input.pdf --out rot.pdf --rotate 1:270
pdfcraft-cli render rot.pdf --page 1 --dpi 180 --out plan_page.png
```

- Rotation is clockwise degrees (`270` turns the usual sideways portrait scan of a landscape plan upright; use `90` if it is upside down).
- Zoom into labels with the repo-root Pillow-based helper: `uv run python scripts/img_inspect.py crop ...` (extend the helper rather than writing ad-hoc parsers). Run `builder.py` with `uv run python` too; Python is uv-managed, not system-installed.
- `cadcraft-cli info input.pdf` fails on a scanned page with "PDF page 1 has no editable vector content"; that confirms it is a raster scan to redraw, not an editable PDF.

## Windows notes

- Install the external tools with `scripts/setup-windows.ps1` (see README); it installs PowerShell 7 (`pwsh`) and adds the CADCraft/PdfCraft install folders to your user PATH without installing Python system-wide.
- Use PowerShell 7 (`pwsh`) for Windows commands. The Python `builder.py` pattern passes JSON through `subprocess` argument lists using `--cmd=<id> <json>` single arguments and avoids shell quoting; run it with `uv run python`.
