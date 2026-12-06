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

from .formats import TGPCDX_FORMATS


def rgb565(value):
    r = (value >> 11) & 31
    g = (value >> 5) & 63
    b = value & 31

    return (
        (r << 3) | (r >> 2),
        (g << 2) | (g >> 4),
        (b << 3) | (b >> 2),
    )


def decode_colour_block(block, dxt1=False):
    c0 = int.from_bytes(block[0:2], "little")
    c1 = int.from_bytes(block[2:4], "little")
    bits = int.from_bytes(block[4:8], "little")

    p0 = rgb565(c0)
    p1 = rgb565(c1)

    if dxt1 and c0 <= c1:
        p2 = tuple((p0[i] + p1[i]) // 2 for i in range(3))
        p3 = (0, 0, 0, 0)
        palette = (p0, p1, p2, p3)

        return [palette[(bits >> (2 * i)) & 3] for i in range(16)]

    p2 = tuple((2 * p0[i] + p1[i]) // 3 for i in range(3))
    p3 = tuple((p0[i] + 2 * p1[i]) // 3 for i in range(3))
    palette = (p0, p1, p2, p3)

    return [palette[(bits >> (2 * i)) & 3] for i in range(16)]


def decode_expl_alpha(block):
    bits = int.from_bytes(block[:8], "little")

    return [((bits >> (4 * i)) & 0xF) * 17 for i in range(16)]


def decode_interp_alpha(block):
    a0, a1 = block[0], block[1]
    indices = int.from_bytes(block[2:8], "little")

    if a0 > a1:
        palette = [
            a0, a1,
            (6 * a0 + a1) // 7,
            (5 * a0 + 2 * a1) // 7,
            (4 * a0 + 3 * a1) // 7,
            (3 * a0 + 4 * a1) // 7,
            (2 * a0 + 5 * a1) // 7,
            (a0 + 6 * a1) // 7,
        ]
    else:
        palette = [
            a0, a1,
            (4 * a0 + a1) // 5,
            (3 * a0 + 2 * a1) // 5,
            (2 * a0 + 3 * a1) // 5,
            (a0 + 4 * a1) // 5,
            0, 255,
        ]

    return [palette[(indices >> (3 * i)) & 7] for i in range(16)]


def decode_compressed_block(block, tgpcdx_format):
    if tgpcdx_format == "HC_IMAGE_FORMAT_COMPRESSED":
        rgb = decode_colour_block(block, dxt1=True)

        return [(*p[:3], 0 if len(p) == 4 else 255) for p in rgb]

    if tgpcdx_format == "HC_IMAGE_FORMAT_COMPRESSED_EXPL_ALPHA":
        alpha = decode_expl_alpha(block)
    
    elif tgpcdx_format == "HC_IMAGE_FORMAT_COMPRESSED_INTERP_ALPHA":
        alpha = decode_interp_alpha(block)
    
    else:
        raise ValueError(f"Unknown compressed format: {tgpcdx_format}")

    rgb = decode_colour_block(block[8:16])

    return [(*rgb[i][:3], alpha[i]) for i in range(16)]


def reorder_channels(pixel, order):
    values = dict(zip(order, pixel))

    return (
        values["R"],
        values["G"],
        values["B"],
        values.get("A", 255),
    )


def decode_uncompressed(data, width, height, tgpcdx_format):
    format_info = TGPCDX_FORMATS[tgpcdx_format]
    bytes_per_pixel = format_info["bytes_per_pixel"]
    order = format_info["default_order"]

    expected = width * height * bytes_per_pixel

    if len(data) != expected:
        raise ValueError(f"{tgpcdx_format}: got {len(data)} bytes; expected {expected}")

    output = bytearray(width * height * 4)

    for offset in range(0, len(data), bytes_per_pixel):
        raw = data[offset:offset + bytes_per_pixel]
        rgba = reorder_channels(raw, order)

        pixel_offset = (offset // bytes_per_pixel) * 4
        output[pixel_offset:pixel_offset + 4] = bytes(rgba)

    return bytes(output)


def decode_compressed(data, width, height, tgpcdx_format):
    blocks_x = (width + 3) // 4
    blocks_y = (height + 3) // 4
    block_size = TGPCDX_FORMATS[tgpcdx_format]["block_size"]

    expected = blocks_x * blocks_y * block_size

    if len(data) != expected:
        raise ValueError(f"{tgpcdx_format}: got {len(data)} bytes; expected {expected}")

    output = bytearray(width * height * 4)
    offset = 0

    for by in range(blocks_y):
        for bx in range(blocks_x):
            block = data[offset:offset + block_size]
            offset += block_size

            decoded = decode_compressed_block(block, tgpcdx_format)

            for i, rgba in enumerate(decoded):
                x = bx * 4 + i % 4
                y = by * 4 + i // 4

                if x >= width or y >= height:
                    continue

                pixel_offset = (y * width + x) * 4
                output[pixel_offset:pixel_offset + 4] = bytes(rgba)

    return bytes(output)


def decode_image(data, width, height, tgpcdx_format):
    uncompressed_formats = (
        "HC_IMAGE_FORMAT_COLA8888",
        "HC_IMAGE_FORMAT_COL888",
    )

    compressed_formats = (
        "HC_IMAGE_FORMAT_COMPRESSED",
        "HC_IMAGE_FORMAT_COMPRESSED_EXPL_ALPHA",
        "HC_IMAGE_FORMAT_COMPRESSED_INTERP_ALPHA",
    )

    if tgpcdx_format in uncompressed_formats:
        return decode_uncompressed(data, width, height, tgpcdx_format)

    if tgpcdx_format in compressed_formats:
        return decode_compressed(data, width, height, tgpcdx_format)

    raise ValueError(f"Unsupported texture format: {tgpcdx_format}")