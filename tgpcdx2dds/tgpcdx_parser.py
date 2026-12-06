"""
This file is part of TgPcDx2Dds.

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

import re
import xml.etree.ElementTree as ET

from .formats import TGPCDX_FORMATS
from .xml_helper import local_name


def local_name(tag):
    return tag.split("}")[-1]


def parse_texture_xml(xml_path):
    root = ET.parse(xml_path).getroot()
    mip_levels = []

    for mip in root.iter():
        if local_name(mip.tag) != "Mip":
            continue

        elements = {
            local_name(element.tag): element
            for element in mip.iter()
        }

        width = int(elements["Width"].text.strip())
        height = int(elements["Height"].text.strip())
        fmt = elements["Format"].text.strip()

        if fmt not in TGPCDX_FORMATS:
            raise ValueError(f"Unsupported texture format: {fmt}")

        blob = elements["blob"].text

        if blob is None:
            raise ValueError(f"Missing blob data for {width}x{height}")

        data = bytes.fromhex(re.sub(r"\s+", "", blob))

        format_info = TGPCDX_FORMATS[fmt]

        if "block_size" in format_info:
            blocks_x = (width + 3) // 4
            blocks_y = (height + 3) // 4
            expected_size = blocks_x * blocks_y * format_info["block_size"]
        else:
            expected_size = width * height * format_info["bytes_per_pixel"]

        if len(data) != expected_size:
            raise ValueError(
                f"Invalid blob size for {width}x{height}: "
                f"expected {expected_size}, got {len(data)}"
            )

        mip_levels.append({
            "format": fmt,
            "width": width,
            "height": height,
            "data": data,
        })

    if not mip_levels:
        raise ValueError("No mip levels found in texture XML.")

    mip_levels.sort(
        key=lambda mip: mip["width"] * mip["height"],
        reverse=True,
    )

    return mip_levels