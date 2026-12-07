"""
This file is part of TgPcDx2DDS.

Copyright (C) 2026 Peter Grønbæk Andersen <peter@grnbk.io>

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

import struct
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image


INPUTS = [
    "texture_test_rgb_col888.TgPcDx.xml",
    "texture_test_rgb_comp.TgPcDx.xml",
    "texture_test_rgba_cola8888.TgPcDx.xml",
    "texture_test_rgba_comp_interp.TgPcDx.xml",
    "texture_test_rgba_comp_expl.TgPcDx.xml",
]

FORMATS = ["auto", "dxt1", "dxt3", "dxt5", "rgba"]
ALPHAS = ["preserve", "discard"]

COMMAND = [sys.executable, "-m", "tgpcdx2dds"]

INPUT_DIR = Path(__file__).parent / "data"


def inspect_dds(path):
    data = path.read_bytes()

    assert len(data) >= 128, "DDS file is smaller than its header."
    assert data[:4] == b"DDS ", "Invalid DDS magic."

    header_size = struct.unpack_from("<I", data, 4)[0]
    assert header_size == 124, f"Invalid DDS header size: {header_size}"

    height, width, pitch = struct.unpack_from("<III", data, 12)
    mip_count = struct.unpack_from("<I", data, 28)[0] or 1
    pixel_flags = struct.unpack_from("<I", data, 80)[0]
    fourcc = data[84:88]
    bit_count = struct.unpack_from("<I", data, 88)[0]

    if fourcc in (b"DXT1", b"DXT3", b"DXT5"):
        dds_format = fourcc.decode("ascii")
        block_size = 8 if dds_format == "DXT1" else 16
    
    elif fourcc == b"\x00\x00\x00\x00" and bit_count == 32:
        dds_format = "RGBA"
        block_size = None
    
    else:
        raise AssertionError(f"Unsupported DDS pixel format: {fourcc!r}, {bit_count} bits")

    expected_size = 128
    mip_width = width
    mip_height = height

    for _ in range(mip_count):
        if block_size is None:
            expected_size += mip_width * mip_height * 4
        else:
            blocks_x = (mip_width + 3) // 4
            blocks_y = (mip_height + 3) // 4
            expected_size += blocks_x * blocks_y * block_size

        mip_width = max(1, mip_width // 2)
        mip_height = max(1, mip_height // 2)

    assert len(data) == expected_size, (f"Incorrect DDS size: expected {expected_size}, got {len(data)}")

    return {
        "width": width,
        "height": height,
        "mip_count": mip_count,
        "format": dds_format,
        "pixel_flags": pixel_flags,
        "pitch": pitch,
    }


@pytest.mark.parametrize("input_name", INPUTS)
@pytest.mark.parametrize("dds_format", FORMATS)
@pytest.mark.parametrize("alpha", ALPHAS)
def test_texture_conversion(tmp_path, input_name, dds_format, alpha):
    input_path = INPUT_DIR / input_name

    assert input_path.is_file(), f"Missing input file: {input_path}"

    texture_name = input_name[:-len(".TgPcDx.xml")]
    output_dir = tmp_path

    result = subprocess.run(
        COMMAND + [
            str(input_path),
            "--dds-format", dds_format,
            "--alpha", alpha,
            "--output", str(output_dir),
        ],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, (
        f"Conversion failed:\n{result.stdout}\n{result.stderr}"
    )

    output_path = output_dir / f"{texture_name}.dds"

    assert output_path.is_file(), f"Output DDS was not created: {output_path}"
    assert output_path.stat().st_size > 128, "Output DDS contains no texture data."

    info = inspect_dds(output_path)

    expected_formats = {
        "dxt1": "DXT1",
        "dxt3": "DXT3",
        "dxt5": "DXT5",
        "rgba": "RGBA",
    }

    if dds_format != "auto":
        assert info["format"] == expected_formats[dds_format]

    with Image.open(output_path) as image:
        image.load()

        assert image.size == (info["width"], info["height"])

        if alpha == "discard" and "A" in image.getbands():
            assert image.getchannel("A").getextrema() == (255, 255), ("Alpha was not fully discarded.")