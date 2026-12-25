"""Builder template for converting a plan into CAD with CADCraft."""

import json
import subprocess
from pathlib import Path

INPUT_NAME = ""  # required: input filename without extension, e.g. "office-plan"
VERSION = ""  # required: target version suffix, e.g. "v1"
PAPER = ""  # required: exact CADCraft paper name from preset, e.g. "A3"
SCALE = ""  # required: plot scale from preset, e.g. "1:150"
LANDSCAPE = True  # choose from preset (True landscape, False portrait)
OUT = Path(__file__).resolve().parent
NAME = f"{INPUT_NAME}-{VERSION}"
DXF, PDF, PNG = OUT / f"{NAME}.dxf", OUT / f"{NAME}.pdf", OUT / f"{NAME}.png"
cmds: list[tuple[str, dict[str, object]]] = []


def add(cid: str, **params: object) -> None:
    """Add a CADCraft command to the builder queue."""
    cmds.append((cid, params))


add("units", insunits=4, lunits=2, luprec=0)  # metric millimetres from the loaded preset
# Add layers/styles from the loaded preset, then walls, labels, dimensions.


def command_arg(cid: str, params: dict[str, object] | None = None) -> str:
    """Format one CADCraft command as a single --cmd= argument.

    The ``--cmd=`` form is required for command ids starting with ``-`` so the
    CLI does not parse them as separate options.
    """
    payload = cid
    if params:
        payload += " " + json.dumps(params, ensure_ascii=False, separators=(",", ":"))
    return f"--cmd={payload}"


def build_commands(commands: list[tuple[str, dict[str, object]]]) -> list[str]:
    """Return the cadcraft-cli run arguments for queued commands."""
    args = ["cadcraft-cli", "run", "--metric"]
    args.extend(command_arg(cid, params) for cid, params in commands)
    return args


def export_args(
    dxf: Path,
    pdf: Path,
    paper: str,
    scale: str,
    *,
    landscape: bool,
) -> list[str]:
    """Return the cadcraft-cli arguments that export the drawing to PDF."""
    export: dict[str, object] = {
        "path": str(pdf),
        "layout": "Model",
        "paper": paper,
        "landscape": landscape,
        "fit": False,
        "scale": scale,
        "center": True,
        "lineweights": True,
        "plotTransparency": True,
    }
    return ["cadcraft-cli", "run", str(dxf), command_arg("exportpdf", export)]


def build(paper: str, scale: str) -> None:
    """Build DXF, PDF, and PNG deliverables with CADCraft and PdfCraft."""
    OUT.mkdir(parents=True, exist_ok=True)
    args = build_commands(cmds)
    subprocess.run([*args, "--save", str(DXF)], check=True)
    subprocess.run(export_args(DXF, PDF, paper, scale, landscape=LANDSCAPE), check=True)
    subprocess.run(
        ["pdfcraft-cli", "render", str(PDF), "--page", "1", "--dpi", "150", "--out", str(PNG)],
        check=True,
    )


if __name__ == "__main__":
    required = (INPUT_NAME, VERSION, PAPER, SCALE)
    if any(not value.strip() for value in required):
        msg = "Set INPUT_NAME, VERSION, PAPER, and SCALE before building."
        raise SystemExit(msg)
    build(paper=PAPER, scale=SCALE)
