---
name: create-preset
description: Create or update a drawing preset in presets/ from user-provided rules, a company or country standard, a document or link, or an existing preset. Use when the user asks to add, create, change, or customize a drawing preset. Not for converting plans; use convert-plan for that. Also for Russian requests like «создай пресет», «добавь пресет», «сделай шаблон оформления».
compatibility: Reads presets/default.md and any supplied source rules; writes presets/<name>.md. Requires cadcraft-cli to verify CADCraft-specific rule values; optional validation with convert-plan requires its toolchain (uv-managed Python + Pillow, cadcraft-cli, pdfcraft-cli, jq).
---

# Create or update a drawing preset

Turn drawing rules into a reusable `presets/<name>.md` that `convert-plan`
loads by name. Start from the repository default and override only what the
user or source changes.

## Working directory

Run all commands from the repository root. This skill is three levels below it
(`.agents/skills/create-preset/SKILL.md`); if the current directory is unclear,
resolve the root with `git rev-parse --show-toplevel` and `cd` there. Paths
below such as `presets/default.md` and `presets/<name>.md` are repository-root
paths.

## 1. Identify the source and target

- Target: `presets/<kebab-case-name>.md`; derive the name from the requested
  preset name or title. If the file exists, summarize the planned changes and
  ask before replacing it unless the user explicitly asked to update it.
- Read `presets/default.md`; its topic headings and rules are the fallback.
- Accept these rule sources:
  - Rules pasted in chat or provided in a file.
  - A company or country standard document, excerpt, URL, or scan (extract the
    applicable drawing rules; preserve references and clause numbers when
    given).
  - An existing named preset as a base (`presets/<name>.md`).
  - A combination: start from an existing preset, then apply supplied source
    rules as overrides.
- Never assume an external standard is already present in `presets/`; build
  the new preset from the supplied material.

**Done when:** target name and source rules are known; overwrite or conflicts
are resolved; any essential missing values are requested or explicitly
defaulted.

## 2. Write the preset

- Put the file at `presets/<name>.md` with a clear title and source note:
  state where the rules came from and that omitted sections inherit
  `presets/default.md`. For formal standards, say this is a practical preset
  for CADCraft, not certified compliance documentation.
- Use the same `##` section headings as `presets/default.md` for overridden
  topics so overlay-by-section loading works. In a non-English preset, keep the
  exact English heading as a prefix with a bilingual heading, for example
  `## Text / Шрифты`; extra sections beyond the default topics may be appended
  with a bilingual heading such as `## Axes and grid marks / Оси`. Omit
  unchanged sections; do not copy the whole default unless the user asks.
- Capture only concrete, actionable drawing rules: units/geometry,
  presentation, layers/lineweights, text, dimensions, sheet/deliverables, and
  verification. Preserve source wording and citations where they matter; never
  invent clauses, values, or compliance claims.
- Keep values usable by CADCraft (layer names/colors/lineweights, model-unit
  text and dimension values, paper/scale, `fit: false`). Where the source gives
  paper-only sizes (mm on sheet), convert with the chosen scale or state the
  scale assumption.
- Presets are metric-only: use millimetres for model units, text heights,
  lineweights, and dimensions. If supplied source rules use other units,
  convert to millimetres and state the assumptions.
- When a rule depends on CADCraft-specific behavior (dimension formatting,
  exact paper names, dimension variables), test the relevant `cadcraft-cli`
  commands and record the working values and assumptions in the preset.
- Do not modify `presets/default.md`, other presets, the skill, or code unless
  the user asks.

**Done when:** the new or updated preset follows the default topic structure
and contains only meaningful overrides plus source and assumption notes.

## 3. Check and hand off

- Re-read `presets/default.md` and `presets/<name>.md`; verify overridden
  headings match and no critical unit, paper, or scale conflict remains.
- If the user asks to test it, run a conversion with
  `Use the convert-plan skill with preset <name> ...` on a small sample and
  report the result. Otherwise just report the file path and usage prompt.
- Give the user the exact next request:
  `Use the convert-plan skill with preset <name> to convert <input>.`
  (replace `<input>` with the actual source path).

**Done when:** `presets/<name>.md` exists, sources and assumptions are listed,
and the user has the invocation and any validation result.
