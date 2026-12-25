# cad-toolkit

This project helps OpenCode Desktop turn a photo, scan, or PDF of a plan into
an editable CAD drawing. You ask in plain language; the assistant does the
technical work and saves the result in this project.

<details>
<summary>For AI agents: clone and bootstrap</summary>

If the user asks you to clone and bootstrap this repository, read these steps
fully before running commands. Example prompt:

```text
Read https://raw.githubusercontent.com/sergeytiron/cad-toolkit/main/README.md and follow its "For AI agents" bootstrap steps: clone the repo and run the bootstrap script.

Then create a new session in the cloned cad-toolkit folder with this prompt, I will continue working in it: "Give me a TLDR on how to use this project."

Once you're done print if anything went wrong and the new session handle so I can switch to it.
```

When setting it up on Windows:

1. Check `git --version` first. Do not search the disk for Git or retry cloning
   if Git is missing. Install Git with the same context-menu-free options used
   by setup:
   `winget install --id Git.Git --exact --source winget --silent --accept-package-agreements --accept-source-agreements --disable-interactivity --custom '/COMPONENTS=gitlfs,assoc,assoc_sh,scalar /o:EditorOption=Notepad /o:DefaultBranchOption=main /o:CRLFOption=CRLFAlways'`
   Then refresh PATH in the current shell
   (`$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')`)
   or run `C:\Program Files\Git\cmd\git.exe` directly (or ask the user to
   install Git).
2. Clone the repository into a user-owned folder, for example
   `%USERPROFILE%\src\cad-toolkit`; do not unpack a ZIP, and do not overwrite an
   existing folder without asking.
3. From the repository root, read `AGENTS.md` and run
   `powershell -ExecutionPolicy Bypass -File .\scripts\setup-windows.ps1`.
   Ask the user to approve any Windows permission prompts.
4. When setup finishes, tell the user to open the cloned folder in OpenCode
   Desktop, close and reopen OpenCode Desktop, and then ask for a conversion
   (for example `Use the convert-plan skill to convert C:\path\plan.pdf.`).
   The project-local skills and updated environment variables load after the
   restart.

</details>

## Quick start

Keep the project folder as a Git repository (clone it rather than unpacking a
ZIP), since the skills use Git to locate the repository root.

1. Open this project folder in OpenCode Desktop.
2. First time on this PC, paste:

   ```text
   Set up this project for me by running scripts/setup-windows.ps1.
   ```

   Approve any permission prompts. When setup finishes, close and reopen
   OpenCode Desktop.
3. Paste a request with your plan path:

   ```text
   Use the convert-plan skill to convert C:\Users\you\Documents\plan.pdf.
   ```

4. Open the `results` folder inside this project folder. Each version has its
   own folder (for example `office-plan-v1`) containing:
   - an editable CAD drawing (`.dxf`),
   - a PDF copy (`.pdf`),
   - a preview image (`.png`),
   - `builder.py`, the build script used for fixes.

## How it works

1. OpenCode loads the project's `convert-plan` skill and reads the drawing
   preset you chose, or the default preset.
2. The assistant inspects the source: it renders PDF pages or opens the image,
   crops and zooms details, and finds likely walls, labels, and dimensions with
   a helper script.
3. It writes `builder.py`, a small Python script describing the drawing's
   walls, labels, dimensions, layers, page size, and scale. Running it with
   `uv run python ...` uses CADCraft to build the drawing and export it.
4. The assistant checks the PDF and preview image, fixes anything wrong in
   `builder.py`, and runs it again.
5. The verified files are saved in `results/`, in a version folder such as
   `office-plan-v1/`.

Nothing is drawn by hand in a CAD editor. The `builder.py` script is the recipe
for the drawing, so later fixes edit that script and rebuild the files.

## What is a skill?

A skill is a folder of written instructions that the assistant loads when your
request matches it. It is not a separate app or plugin — it is a plain-English
playbook kept in this project under `.agents/skills/`, with an optional template
or reference notes alongside it. OpenCode Desktop finds these automatically
when you open the project.

This project includes two skills:

- **`convert-plan`** — how to read a plan, draw it with CADCraft, check the
  result, and save versioned files in `results/`. It also includes a builder
  template and notes on CADCraft commands.
- **`create-preset`** — how to turn drawing rules from you, your company, or a
  standard into a reusable preset file in `presets/`.

Mention the skill name in your request (for example “Use the `convert-plan`
skill…”), and the assistant reads that playbook before starting.

## Versions, fixes, and limits

- Each new conversion creates the next version folder (`-v1`, `-v2`, ...); the
  highest number is the latest.
- A fix updates that version folder in place; mention a version number such as
  “fix office-plan v2” to fix an older one.
- A clear PDF, scan, or photo works best. Mention any measurements or scale you
  know.
- Drawings are produced in millimetres; plans in feet or inches are not
  supported directly.

## Drawing presets

Two ready-made presets are included in `presets/`:

- `presets/default.md` — default drawing rules.
- `presets/gost-example.md` — example based on Russian GOST drawing standards.

To choose a preset, mention its name in your request:

```text
Use the convert-plan skill with preset gost-example to convert C:\Users\you\Documents\plan.pdf.
```

To create another preset from an existing preset, your company rules, or a
country standard:

```text
Use the create-preset skill to create a preset called company-plan from these rules: ...
```

Paste the rules or point to the document/link. Once created, mention the preset
name when converting.

## Why Python?

Two things in this project use Python:

- **`builder.py`** (created for every result) is the drawing recipe. It calls
  CADCraft for each wall, label, dimension, and export. Keeping it as a script
  makes rebuilds exact, repeatable, and easy to adjust.
- **`scripts/img_inspect.py`** is a helper the assistant uses to inspect plans:
  it prepares page images (PDF rendering is delegated to PdfCraft), crops and
  zooms areas, finds long dark wall lines, and measures dark-pixel bounding
  boxes.

Every Python script, including `builder.py`, is run through
`uv run python ...`. uv downloads and manages a private Python 3.15 in the
project's gitignored `.uv-python/` folder; Python is never installed
system-wide or added to your PATH.

## Dependencies

Setup has two parts: external tools are installed with `winget`, and the Python
environment is downloaded and managed by `uv`.

External tools installed with winget (already-installed tools are skipped):

| Tool | What it is | Why it is needed |
| --- | --- | --- |
| Git | Version control | Tracks the project and your results; skills use it to find the project root. |
| PowerShell 7 (`pwsh`) | Modern Windows command shell | Used for later commands on Windows; the first setup run uses the built-in Windows PowerShell. |
| CADCraft (`cadcraft-cli`) | CAD program with a command-line interface | Builds the drawing and exports `.dxf` and `.pdf`. |
| PdfCraft (`pdfcraft-cli`) | PDF tool | Renders PDF pages for inspection and turns output PDFs into `.png` previews. |
| uv | Python project and package manager | Downloads and manages private Python 3.15, installs the locked Python packages, and runs Python scripts. |
| jq | JSON filter tool | Filters CADCraft's command documentation to the commands being used. |

Python environment managed by uv:

- **Python 3.15 (uv-managed)** — downloaded into `.uv-python/` with
  `uv python install --no-bin --no-registry 3.15`. It is not installed
  system-wide, not registered in Windows, and not added to PATH.
- **Pillow** — Python image library used by `scripts/img_inspect.py` to crop,
  zoom, rotate, and analyze photos and scans.
- **pytest, mypy, ruff** — development-only checking tools.

Setup runs `uv sync --locked --managed-python`, which creates `.venv` from the
uv-managed Python and installs the exact package versions from `pyproject.toml`
and `uv.lock`. The project config (`python-preference = "only-managed"`) makes
uv reject any system Python. Caches stay inside the repo and are gitignored:
uv's package cache in `.uv-cache/`, its managed Python in `.uv-python/`, and
Python bytecode in `.pycache/`. Setup saves `UV_CACHE_DIR`,
`UV_PYTHON_INSTALL_DIR`, and `PYTHONPYCACHEPREFIX` as user environment
variables pointing there so commands and agent sandboxes stay inside the
project folder.

Setup also adds the CADCraft and PdfCraft folders to your user PATH, preserving
your existing PATH entries; Python itself is not added to PATH. Only Python
package versions are locked — external tools installed by winget use the
available versions (tested with CADCraft 0.22.1 and PdfCraft 0.23.2). Setup is
needed once per PC; if you move the project folder, run setup again so the
local paths are updated.
