"""Behavior tests for the retained builder template."""

import json
import runpy
import subprocess
import sys
from pathlib import Path
from typing import Any, cast
lazy from collections.abc import Callable

REPO_ROOT = Path(__file__).resolve().parents[1]
BUILDER_ASSET = REPO_ROOT / ".agents" / "skills" / "convert-plan" / "assets" / "builder.py"


def load_builder_namespace() -> dict[str, Any]:
    """Load the builder template as a module namespace without running its guard."""
    return runpy.run_path(str(BUILDER_ASSET), run_name="builder_asset")


def test_builder_command_arguments_handle_dash_ids(tmp_path: Path) -> None:
    """Dash-prefixed command ids become one --cmd= token; export payload is literal."""
    namespace = load_builder_namespace()
    command_arg = cast("Callable[[str, dict[str, object] | None], str]", namespace["command_arg"])
    build_commands = cast(
        "Callable[[list[tuple[str, dict[str, object]]]], list[str]]", namespace["build_commands"]
    )
    export_args = cast("Callable[..., list[str]]", namespace["export_args"])
    dash_arg = command_arg("-dimstyle", {"option": "list"})
    assert dash_arg == '--cmd=-dimstyle {"option":"list"}'
    args = build_commands([("-dimstyle", {"option": "list"})])
    assert args[:3] == ["cadcraft-cli", "run", "--metric"]
    assert args[3] == dash_arg
    assert "--cmd" not in args

    export = export_args(tmp_path / "a.dxf", tmp_path / "a.pdf", "A3", "1:100", landscape=True)
    assert export[:2] == ["cadcraft-cli", "run"]
    command = export[3]
    assert command.startswith("--cmd=exportpdf ")
    payload = cast("dict[str, object]", json.loads(command.removeprefix("--cmd=exportpdf ")))
    assert payload["fit"] is False
    assert payload["paper"] == "A3"
    assert payload["scale"] == "1:100"
    assert payload["landscape"] is True


def test_builder_asset_requires_configuration() -> None:
    """The builder template fails clearly until required constants are set."""
    result = subprocess.run(
        [sys.executable, str(BUILDER_ASSET)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert result.returncode != 0
    assert "Set INPUT_NAME, VERSION, PAPER, and SCALE" in result.stderr
