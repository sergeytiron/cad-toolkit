# Agent notes

Human usage and onboarding are in `README.md`. This file records repository
conventions that are not obvious from the code.

## Source of truth

- **Precedence:** explicit user instructions > named preset > `presets/default.md`
  > `.agents/skills/convert-plan/references/cadcraft-cli.md` cache for drawing
  rules; for command schemas, live `cadcraft-cli commands --compact` output
  outranks the cache.
- **Drawing behavior:** `.agents/skills/convert-plan/SKILL.md` defines the
  workflow; `presets/<name>.md` defines drawing rules, with
  `presets/default.md` as the fallback. Change workflow in the skill and
  visual/drafting rules in the relevant preset.
- **Preset creation:** use `.agents/skills/create-preset/SKILL.md` to create or
  update a preset from an existing preset, user-provided rules, or a company or
  country standard document/link. Keep preset headings aligned with
  `presets/default.md` so section overrides work.
- **CADCraft commands:** the installed `cadcraft-cli commands --compact` catalog
  is authoritative. `.agents/skills/convert-plan/references/cadcraft-cli.md` is
  a tested cache; refresh it when live schemas or behavior differ. Keep skill
  frontmatter `description` and `compatibility` current when dependencies or
  triggers change.
- **GOST example:** `presets/gost-example.md` intentionally preserves Russian
  wording and GOST clause references. Keep it in Russian when editing and treat
  it as a practical example, not a certified working-documentation standard.
- Generated DXF files are never hand-edited; make changes through the skill's
  retained `builder.py` and regenerate. A fix edits the target version's
  builder in place; only a new conversion creates the next version folder.

## Environment and checks

- Run Python tooling through `uv run ...`; do not rely on the system Python or
  bare `pip`. Python 3.15 is uv-managed (`.python-version`; `[tool.uv]
  python-preference = "only-managed"` in `pyproject.toml`) and is never
  installed system-wide — setup downloads it with `uv python install --no-bin
  --no-registry 3.15` into the gitignored `.uv-python/` folder and runs
  everything through `uv`.
- Keep uv caches inside the repo: `[tool.uv] cache-dir = ".uv-cache"` in
  `pyproject.toml`, and Windows setup persists `UV_CACHE_DIR`,
  `UV_PYTHON_INSTALL_DIR`, and `PYTHONPYCACHEPREFIX` as user environment
  variables pointing at `.uv-cache/`, `.uv-python/`, and `.pycache/`. All three
  folders are gitignored and must not be committed.
- Before finishing code changes, run:
  `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy`,
  `uv run pytest` (`uv run mypy` with no path uses `pyproject.toml` and includes
  the builder template; passing `.` skips hidden `.agents` files).
- Required external executables: `git`, `uv`, `jq`,
  `cadcraft-cli` (tested with 0.22.1), and `pdfcraft-cli` (tested with 0.23.2);
  on Windows use PowerShell 7 (`pwsh`), installed by the bootstrap. Install the
  external tools, then let `uv` download its managed Python 3.15 and run
  `uv sync --locked --managed-python` in the repository root — do not install
  Python system-wide.
- `scripts/img_inspect.py` is the shared Pillow-based raster inspection helper.
  Add raster inspection behavior there with tests in `tests/`; keep PDF
  rendering delegated to `pdfcraft-cli`.
- The project targets metric-only Europe/Asia workflows: keep presets and
  conversions in millimetres; do not add imperial unit support or presets.
- Known CADCraft 0.22.1 quirks: `exportpdf` requires `"fit": false` to honor a
  scale; the built-in stroke font ignores `widthFactor` (use height). Verify
  quirks against `cadcraft-cli --version` and live docs when versions change.
- On Windows run
  `powershell -ExecutionPolicy Bypass -File .\scripts\setup-windows.ps1` from
  the repository root when the user asks to set up or bootstrap the project; it
  installs the winget packages (including PowerShell 7), safely adds the
  CADCraft/PdfCraft install folders to user PATH, sets uv's cache, Python
  install, and bytecode cache directories to `.uv-cache/`, `.uv-python/`, and
  `.pycache/` inside the repo (persisted as user env vars and gitignored),
  downloads uv-managed Python 3.15 (`--no-bin --no-registry`), runs
  `uv sync --locked --managed-python`, and smoke-tests
  `uv run --managed-python python` and the helper. Use `pwsh` for subsequent
  Windows commands.

## Skill source

- Edit skills directly in `.agents/skills/<name>/`; each is consumed as a
  folder, with no packaging or archive step. Keep `SKILL.md` as a concise
  router, put copied templates in `assets/`, and keep detail one level deep in
  `references/`.
- `tests/test_img_inspect.py` covers the inspection helper's behavior;
  `tests/test_builder.py` covers the builder template's command arguments and
  configuration guard. Tests use synthetic Pillow images and no static content
  checks.
- Skill commands assume the repository root as the working directory because
  the helper is at `scripts/img_inspect.py` and presets are at `presets/`.
- Keep `.agents/skills/convert-plan/references/cadcraft-cli.md` non-normative
  for numeric drawing values: those come from the loaded preset; refresh the
  cache's tested versions and syntax when live CLI output differs.

## Repository artifacts

- Result folders under `results/` are part of the user's project state and are
  intentionally not ignored by `.gitignore`. Each published version keeps its
  `builder.py` with the deliverables in `results/<input-name>-vN/`.
- Use the platform temp directory (`$env:TEMP` on Windows, `/tmp` on Unix) for
  scratch staging files.
- The repository contains no sample sketches or evaluation fixtures; write
  tests against synthetic Pillow images in `tests/`.
