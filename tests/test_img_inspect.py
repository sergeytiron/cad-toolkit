"""Tests for the CAD inspection helper."""

import argparse
import json
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from scripts.img_inspect import (
    LineOptions,
    crop_roi,
    detect_lines,
    load_image,
    main,
    mask_of,
    parse_box,
)


def test_parse_box_valid() -> None:
    """A normal four-value box is parsed into integer coordinates."""
    assert parse_box("1,2,30,40") == (1, 2, 30, 40)


@pytest.mark.parametrize(
    "text",
    ["1,2,3", "a,b,c,d", "0,0,inf,10", "0,0,nan,10", "30,2,10,40", "5,5,5,10"],
)
def test_parse_box_invalid(text: str) -> None:
    """Malformed, non-finite, or inverted boxes are rejected."""
    with pytest.raises(argparse.ArgumentTypeError):
        parse_box(text)


def test_mask_bbox() -> None:
    """Threshold mask bounds match a drawn dark rectangle."""
    image = Image.new("RGB", (100, 80), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((20, 10, 49, 39), fill="black")
    bbox = mask_of(image, 100).getbbox()
    assert bbox == (20, 10, 50, 40)


def test_transparent_background_is_ignored() -> None:
    """Fully transparent black pixels do not count as dark content."""
    empty = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    assert mask_of(empty, 100).getbbox() is None
    image = Image.new("RGBA", (20, 20), (0, 0, 0, 0))
    ImageDraw.Draw(image).rectangle((5, 6, 9, 10), fill=(0, 0, 0, 255))
    assert mask_of(image, 100).getbbox() == (5, 6, 10, 11)


def test_crop_roi_clamps() -> None:
    """ROI cropping clamps out-of-bounds coordinates and returns offsets."""
    image = Image.new("RGB", (50, 30), "white")
    cropped, offset = crop_roi(image, (-10, -5, 100, 100))
    assert cropped.size == (50, 30)
    assert offset == (0, 0)
    with pytest.raises(ValueError, match="does not intersect"):
        crop_roi(image, (100, 100, 200, 200))


def test_detect_lines(tmp_path: Path) -> None:
    """Synthetic strokes produce half-open segments with exact coordinates."""
    image = Image.new("RGB", (140, 100), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 30, 130, 31), fill="black")
    draw.rectangle((70, 10, 71, 90), fill="black")
    path = tmp_path / "synthetic.png"
    image.save(path)
    loaded = load_image(path)
    segments = detect_lines(
        loaded,
        LineOptions(threshold=100, min_len=20, gap=2, orientation="both", roi=None, limit=20),
    )
    assert {
        "orientation": "h",
        "x0": 10,
        "x1": 131,
        "y0": 30,
        "y1": 32,
        "length": 121,
    } in segments
    assert {
        "orientation": "v",
        "x0": 70,
        "x1": 72,
        "y0": 10,
        "y1": 91,
        "length": 81,
    } in segments


def test_detect_lines_roi_offsets_and_validation() -> None:
    """ROI coordinates are offset correctly and invalid options raise."""
    image = Image.new("RGB", (100, 100), "white")
    ImageDraw.Draw(image).rectangle((30, 20, 79, 21), fill="black")
    options = LineOptions(roi=(20, 10, 90, 40), orientation="h", min_len=10, gap=1, limit=10)
    segments = detect_lines(image, options)
    assert segments == [
        {
            "orientation": "h",
            "x0": 30,
            "x1": 80,
            "y0": 20,
            "y1": 22,
            "length": 50,
        }
    ]
    with pytest.raises(ValueError, match="orientation"):
        detect_lines(image, LineOptions(orientation="diagonal"))
    with pytest.raises(ValueError, match="limit"):
        detect_lines(image, LineOptions(limit=-1))


def test_load_image_rotate(tmp_path: Path) -> None:
    """Rotation swaps image dimensions."""
    image = Image.new("RGB", (40, 20), "white")
    path = tmp_path / "rotate.png"
    image.save(path)
    assert load_image(path, rotate=90).size == (20, 40)


def test_load_image_pdf_render(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """PDF inputs call pdfcraft-cli render and normalize the rendered page."""
    pdf = tmp_path / "input.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    captured: list[str] = []

    def fake_which(name: str) -> str | None:
        return "/usr/bin/pdfcraft-cli" if name == "pdfcraft-cli" else None

    def fake_run(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        captured.extend(args)
        out = Path(args[args.index("--out") + 1])
        Image.new("RGBA", (12, 8), (0, 0, 0, 0)).save(out)
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr("scripts.img_inspect.shutil.which", fake_which)
    monkeypatch.setattr("scripts.img_inspect.subprocess.run", fake_run)
    image = load_image(pdf, page=2, dpi=220, rotate=90)
    assert image.size == (8, 12)
    assert image.getpixel((0, 0)) == (255, 255, 255)
    assert captured[:3] == ["pdfcraft-cli", "render", str(pdf)]
    assert captured[captured.index("--page") + 1] == "2"
    assert captured[captured.index("--dpi") + 1] == "220"


def test_load_image_pdf_failures(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Missing pdfcraft-cli or a failed render exits with an error."""
    pdf = tmp_path / "input.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    monkeypatch.setattr("scripts.img_inspect.shutil.which", lambda _: None)
    with pytest.raises(SystemExit, match="pdfcraft-cli"):
        load_image(pdf)

    monkeypatch.setattr("scripts.img_inspect.shutil.which", lambda _: "/usr/bin/pdfcraft-cli")
    monkeypatch.setattr(
        "scripts.img_inspect.subprocess.run",
        lambda args, **_: subprocess.CompletedProcess(args, 3, "", "render failed"),
    )
    with pytest.raises(SystemExit) as error:
        load_image(pdf)
    assert error.value.code == 3


def test_cli_bbox_and_crop_round_trip(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The bbox command reports half-open bounds usable with crop, including 1 px."""
    image = Image.new("RGB", (100, 80), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((20, 10, 49, 39), fill="black")
    draw.point((7, 9), fill="black")
    path = tmp_path / "image.png"
    image.save(path)

    main(["bbox", str(path), "--roi", "10,5,60,50"])
    payload = json.loads(capsys.readouterr().out)
    assert payload == {
        "bbox": [20, 10, 50, 40],
        "width": 30,
        "height": 30,
        "center": [35.0, 25.0],
    }
    out = tmp_path / "crop.png"
    main(["crop", str(path), str(out), "--box", "20,10,50,40"])
    with Image.open(out) as cropped:
        assert cropped.size == (30, 30)
    capsys.readouterr()

    main(["bbox", str(path), "--roi", "0,0,10,20"])
    single = json.loads(capsys.readouterr().out)
    assert single["bbox"] == [7, 9, 8, 10]


def test_cli_crop_clamps_and_rejects_outside(tmp_path: Path) -> None:
    """Crop clamps partially outside boxes and rejects fully outside boxes."""
    image = Image.new("RGB", (40, 30), "white")
    path = tmp_path / "image.png"
    image.save(path)
    out = tmp_path / "crop.png"
    main(["crop", str(path), str(out), "--box", "30,20,100,100"])
    with Image.open(out) as cropped:
        assert cropped.size == (10, 10)
    with pytest.raises(ValueError, match="does not intersect"):
        main(["crop", str(path), str(out), "--box", "100,100,200,200"])
    with pytest.raises(SystemExit):
        main(["crop", str(path), str(out), "--box", "0,0,10,10", "--scale", "nan"])
