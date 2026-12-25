---
name: convert-plan
description: Convert a floor plan, equipment layout, or schematic from a PDF, image, or sketch into a clean editable CAD drawing (DXF, PDF, PNG) using cadcraft-cli and a drawing preset. Use for convert-plan, plan-to-CAD, trace, vectorize, or redraw requests and follow-up fixes to existing results, including Russian «перерисуй схему», «перерисуй план помещения», «переведи скан в DXF». Do not use to create or edit presets; use create-preset for that.
compatibility: Requires cadcraft-cli; uv-managed Python 3.15 + Pillow via uv run for scripts/img_inspect.py and builder.py; pdfcraft-cli for PDF rendering/PNG preview; jq for filtered command docs. Reads repo-root presets/<name>.md with presets/default.md fallback.
---

# Convert a plan or schematic to CAD

Turn a PDF scan, photo, or sketch into a clean editable drawing in real
millimetres. Reproduce walls, openings, partitions, labels, and meaningful
dimensions; normalize sketch quirks according to the loaded preset.

## Working directory and platform

Run all commands from the repository root. This skill is three levels below it
(`.agents/skills/convert-plan/SKILL.md`); if the current directory is unclear,
resolve the root with `git rev-parse --show-toplevel` and `cd` there. Paths
below such as `presets/`, `scripts/img_inspect.py`, and `results/` are
repository-root paths.

Target platform is Windows 11 with PowerShell 7 (`pwsh`); examples use
`$env:TEMP` for scratch staging (on Unix-like systems use `/tmp`). Use
`uv run python ...` for every Python script — do not call `python` directly.

## 0. Load the drawing preset

Presets are Markdown files in the repo-root `presets/` folder.

- Named preset (for example “use convert-plan with preset `gost-example`”):
  read `presets/<name>.md` as overrides on top of `presets/default.md`.
  Sections use the default preset's English `##` headings, optionally as a
  bilingual `## English heading / Translated heading` prefix.
- No named preset: read `presets/default.md`.
- Missing named preset: list `presets/*.md` and report the missing name;
  stop rather than silently falling back.
- Explicit user instructions take precedence over the preset.
- Apply the preset's units, layers/lineweights, text, symbols, dimensions,
  sheet/output settings, and verification checklist throughout.

**Done when:** the preset files are read (or a missing name is reported) and
you know the required layers, text sizes, dimension style, and sheet settings.

## 1. Load live CADCraft docs

CADCraft changes quickly; query the installed CLI before drawing. Load the
version and the schemas for the core 2D commands (about 6 KB):

```powershell
cadcraft-cli --version
cadcraft-cli commands --compact | jq -c '[.[] | select(.id as $i | ["units","layer.new","layer.current","line","pline","rectang","circle","arc","ellipse","text","mtext","style","style.current","dimstyle","dimlinear","exportpdf","texts","entities","audit"] | index($i))]'
```

Look up any other command on demand with `cadcraft-cli commands <id> --compact`
(the filter is a substring match; check the returned id). Command ids beginning
with `-` must be passed in one `--cmd=` argument, e.g.
`--cmd='-dimstyle {"option":"list"}'`; dimension variables are set with
`dimstyle`, not `-dimstyle`. The Python `builder.py` helper passes JSON through
`subprocess` argument lists and avoids shell quoting. Tested command shapes and
pitfalls are in `references/cadcraft-cli.md`; the live catalog wins where they
differ.

**Done when:** current version and relevant command schemas are loaded.

## 2. Inspect the source

Use the repo-root Pillow-based raster helper `scripts/img_inspect.py` from the
repository root for raster inspection (PDF rendering is delegated to
PdfCraft):

```powershell
# source PDF/image -> PNG; PDF uses pdfcraft-cli, image uses Pillow
uv run python scripts/img_inspect.py prep source.pdf "$env:TEMP\plan\page.png" --page 1 --dpi 220 --rotate 270

# zoom a detail (top-left pixel coordinates)
uv run python scripts/img_inspect.py crop "$env:TEMP\plan\page.png" "$env:TEMP\plan\detail.png" --box 300,250,1450,900 --scale 2

# long dark line bands (wall candidates)
uv run python scripts/img_inspect.py lines "$env:TEMP\plan\page.png" --threshold 190 --min-len 80 --roi 300,250,1450,900

# dark-pixel bounding box of marks/text in a region
uv run python scripts/img_inspect.py bbox "$env:TEMP\plan\page.png" --roi 900,600,1300,750 --threshold 180
```

- `--rotate` is clockwise degrees: a portrait landscape-plan scan usually needs
  `270`; use `90` if it is upside down. Verify the rendered page.
- Render at 180–220 dpi for overview; crop/zoom small regions for handwriting.
- `--box`/`--roi` are Pillow crop bounds `[x0,y0,x1,y1)` (x1/y1 exclusive).
  `lines` segments and `bbox` use the same half-open pixel bounds, so their
  coordinates can be fed back as boxes without losing a row/column.
- Record what the plan needs: overall and bay/room dimensions, wall segments and
  opening gaps, thin partitions, exact labels, dimension chains, cropped edges.
  Skip page headers and form fields.
- Written dimensions are ground truth. Calibrate one uniform pixel→mm scale from
  two known extents or lines, then use `lines`/`bbox` coordinates for the rest.
  Apply the loaded preset for units, origin, snapping, and completion of
  cropped edges; report any completed edge as an assumption.

**Done when:** required geometry, labels, and dimension chains are recorded and
the pixel→mm calibration is fixed.

## 3. Build with a retained builder.py

Keep a `builder.py` for every version; it is a deliverable and the source of
truth for later fixes, including in a new session. Work in a temporary staging
folder such as `$env:TEMP\cad-stage\<input-name>-v<N>` so failed attempts never
touch `results/`.

Copy this skill's template from `.agents/skills/convert-plan/assets/builder.py`
into the staging folder as `builder.py` and edit that copy. Set the required
constants from the source and preset:

- `INPUT_NAME` — source input filename without its extension (`office-plan.pdf` →
  `office-plan`)
- `VERSION` — target version folder suffix (`v1`, `v2`, ...)
- `PAPER` and `SCALE` — exact paper name and plot scale from the preset
- `LANDSCAPE` — orientation from the preset

The template writes `<input-name>-vN.dxf`, `.pdf`, and `.png` next to itself and
starts a metric CADCraft drawing. Fill in layers, styles, geometry, labels,
dimensions, paper, and scale from the loaded preset, then run the staged copy
with `uv run python`:

```powershell
uv run python "$env:TEMP\cad-stage\office-plan-v1\builder.py"
```

Build in this order:
1. Units (metric millimetres), layers, and text styles from the loaded preset.
2. Walls as individual `line`/`pline` segments stopping at every opening; put
   thin partitions on the preset's partition layer.
3. Labels and symbols from the loaded preset, one `text` per line, clear of
   geometry.
4. Dimension style and `dimlinear` chains from the loaded preset.
5. Run the staged `builder.py` with `uv run python`, inspect output, fix
   concrete defects, rerun; never edit the DXF by hand. Publish `builder.py`
   with the verified files.

Known CADCraft 0.22.1 tool quirks (verify if version changed):
- `exportpdf` fits to paper unless `"fit": false` is explicit; choose paper and
  scale so the drawing fits.
- The built-in stroke font ignores `widthFactor`; control width with height.

**Done when:** the staged `builder.py` runs without error via `uv run python`
and produces DXF, PDF, and PNG using the preset's sheet settings.

## 4. Verify

Example for `INPUT_NAME=office-plan`, `VERSION=v1`; use the actual staged paths:

```powershell
cadcraft-cli info "$env:TEMP\cad-stage\office-plan-v1\office-plan-v1.dxf" --compact
pdfcraft-cli info "$env:TEMP\cad-stage\office-plan-v1\office-plan-v1.pdf"
pdfcraft-cli render "$env:TEMP\cad-stage\office-plan-v1\office-plan-v1.pdf" --page 1 --dpi 150 --out "$env:TEMP\cad-stage\office-plan-v1\office-plan-v1.png"
```

Read the rendered PNG and check it against the source and the loaded preset's
verification checklist. Fix the staged `builder.py` and rerun with
`uv run python`; never hand-edit the DXF.

**Done when:** the checklist passes, `skipped`/`readNotes` are empty, and the
PDF is one expected page.

## 5. Publish, deliver, and optionally open

Always publish to `results/` in the repository root; do not ask the user for
an output location. Derive `INPUT_NAME` from the input filename without its
extension (`office-plan.pdf` → `office-plan`). Put each version in its own
folder with its retained `builder.py`; never keep unversioned current files or
duplicates elsewhere.

```text
results/
  office-plan-v1/
    office-plan-v1.dxf
    office-plan-v1.pdf
    office-plan-v1.png
    builder.py
  office-plan-v2/
    office-plan-v2.dxf
    office-plan-v2.pdf
    office-plan-v2.png
    builder.py
```

- Build and verify staged copies before touching `results/`.
- New conversion: when the user invokes this skill to convert/redraw a plan,
  choose `N` as the next version number (highest existing `<input-name>-vN` folder +
  1; first version is 1). Publish the staged `builder.py` and
  `<input-name>-v<N>.dxf`, `.pdf`, `.png` into `results/<input-name>-v<N>/`. Never
  overwrite an existing version folder this way.
- Follow-up fix: when the user asks to fix/change an existing result instead of
  converting a plan, update the target version in place. Copy that folder's
  `builder.py` to the staging folder, edit the staged copy, rebuild with
  `uv run python` and verify, then replace the target folder's `builder.py` plus
  `<input-name>-vN.dxf`, `.pdf`, and `.png` with the verified staged files. Do
  not create a new version; if the target is missing, list available versions
  and stop.
  Resolve the target as follows:
  - Named input + version (for example “fix office-plan v2”):
    `results/office-plan-v2/`.
  - Version only (for example “fix v2”): find all `results/*-v2/` folders. If
    exactly one matches, use it; if several match, list them and ask which
    result to fix rather than guessing.
  - No version: if the user names an input, use its highest version; if only
    one input has results, use its highest version; if several inputs exist,
    list them and ask which result to fix.
- If publishing or verification fails, leave every existing version unchanged.
- Do not create extra files such as a README unless asked.
  Deliver the absolute paths of the published `.dxf`, `.pdf`, and `.png`, the
  applied preset, and any assumptions. Open CADCraft only if the user asks:
  on Windows launch the DXF with
  `Start-Process cadcraft -ArgumentList (Resolve-Path 'results\office-plan-v1\office-plan-v1.dxf').Path`
  (or tell the user to open it from the CADCraft app if `cadcraft` is not on
  PATH).

If GUI automation is available, focus CADCraft and type `zoom` Enter, `e` Enter
to fit; leave the process running if opened.

**Done when:** the target version folder contains its verified build files
(`builder.py` and `<input-name>-vN.dxf`, `.pdf`, `.png`), other version folders are
untouched without duplicates, the requested files are reported with absolute
paths, the applied preset is named, and assumptions are listed. Call an
unmeasured sketch result a schematic redraw, not a measured working drawing.
