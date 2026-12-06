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

from .texture_decoder import decode_image


def _rgb565(pixel):
    r = (pixel[0] * 31 + 127) // 255
    g = (pixel[1] * 63 + 127) // 255
    b = (pixel[2] * 31 + 127) // 255

    return (r << 11) | (g << 5) | b


def _unpack565(value):
    r = (value >> 11) & 31
    g = (value >> 5) & 63
    b = value & 31

    return (
        (r << 3) | (r >> 2),
        (g << 2) | (g >> 4),
        (b << 3) | (b >> 2),
    )


def _encode_colour_block(pixels, allow_transparency=False):
    opaque = [p for p in pixels if p[3] >= 128]

    if not opaque:
        opaque = [(0, 0, 0, 255)]

    darkest = min(opaque, key=lambda p: p[0] + p[1] + p[2])
    brightest = max(opaque, key=lambda p: p[0] + p[1] + p[2])

    c0 = _rgb565(brightest)
    c1 = _rgb565(darkest)

    transparent = allow_transparency and any(p[3] < 128 for p in pixels)

    if transparent:
        if c0 > c1:
            c0, c1 = c1, c0
    else:
        if c0 <= c1:
            c0, c1 = c1, c0

        if c0 == c1:
            if c0 < 0xFFFF:
                c0 += 1
            else:
                c1 -= 1

    p0 = _unpack565(c0)
    p1 = _unpack565(c1)

    if c0 > c1:
        p2 = tuple((2 * p0[i] + p1[i]) // 3 for i in range(3))
        p3 = tuple((p0[i] + 2 * p1[i]) // 3 for i in range(3))
        palette = (p0, p1, p2, p3)
    else:
        p2 = tuple((p0[i] + p1[i]) // 2 for i in range(3))
        palette = (p0, p1, p2, (0, 0, 0))

    indices = 0

    for i, pixel in enumerate(pixels):
        if transparent and pixel[3] < 128:
            index = 3
        else:
            index = min(
                range(3 if transparent else 4),
                key=lambda j: sum(
                    (pixel[k] - palette[j][k]) ** 2
                    for k in range(3)
                ),
            )

        indices |= index << (2 * i)

    return (
        c0.to_bytes(2, "little")
        + c1.to_bytes(2, "little")
        + indices.to_bytes(4, "little")
    )


def _encode_dxt3_alpha(pixels):
    bits = 0

    for i, pixel in enumerate(pixels):
        alpha = (pixel[3] + 8) // 17
        alpha = max(0, min(15, alpha))
        bits |= alpha << (4 * i)

    return bits.to_bytes(8, "little")


def _dxt5_alpha_palette(a0, a1):
    if a0 > a1:
        return [
            a0, a1,
            (6 * a0 + a1) // 7,
            (5 * a0 + 2 * a1) // 7,
            (4 * a0 + 3 * a1) // 7,
            (3 * a0 + 4 * a1) // 7,
            (2 * a0 + 5 * a1) // 7,
            (a0 + 6 * a1) // 7,
        ]

    return [
        a0, a1,
        (4 * a0 + a1) // 5,
        (3 * a0 + 2 * a1) // 5,
        (2 * a0 + 3 * a1) // 5,
        (a0 + 4 * a1) // 5,
        0, 255,
    ]


def _encode_dxt5_alpha(pixels):
    alphas = [p[3] for p in pixels]
    a0 = max(alphas)
    a1 = min(alphas)

    palette = _dxt5_alpha_palette(a0, a1)
    indices = 0

    for i, alpha in enumerate(alphas):
        index = min(
            range(8),
            key=lambda j: abs(alpha - palette[j]),
        )
        indices |= index << (3 * i)

    return (
        bytes((a0, a1))
        + indices.to_bytes(6, "little")
    )


def _get_block(pixels, width, height, bx, by):
    block = []

    for y in range(4):
        for x in range(4):
            px = bx * 4 + x
            py = by * 4 + y

            if px < width and py < height:
                offset = (py * width + px) * 4
                block.append(tuple(pixels[offset:offset + 4]))
            else:
                block.append((0, 0, 0, 0))

    return block


def _encode_compressed(pixels, width, height, dds_format, alpha):
    blocks_x = (width + 3) // 4
    blocks_y = (height + 3) // 4
    output = bytearray()

    for by in range(blocks_y):
        for bx in range(blocks_x):
            block = _get_block(pixels, width, height, bx, by)

            if alpha == "discard":
                block = [
                    (p[0], p[1], p[2], 255)
                    for p in block
                ]

            if dds_format == "dxt1":
                output.extend(
                    _encode_colour_block(
                        block,
                        allow_transparency=(alpha == "preserve"),
                    )
                )

            elif dds_format == "dxt3":
                output.extend(_encode_dxt3_alpha(block))
                output.extend(_encode_colour_block(block))

            elif dds_format == "dxt5":
                output.extend(_encode_dxt5_alpha(block))
                output.extend(_encode_colour_block(block))

            else:
                raise ValueError(f"Unsupported DDS format: {dds_format}")

    return bytes(output)


def encode_image(data, width, height, source_format, dds_format, alpha):
    if alpha not in ("preserve", "discard"):
        raise ValueError(f"Unsupported alpha option: {alpha}")

    source_formats = {
        "HC_IMAGE_FORMAT_COMPRESSED": "dxt1",
        "HC_IMAGE_FORMAT_COMPRESSED_EXPL_ALPHA": "dxt3",
        "HC_IMAGE_FORMAT_COMPRESSED_INTERP_ALPHA": "dxt5",
    }

    if (
        dds_format == "auto"
        or (
            dds_format == source_formats.get(source_format)
            and alpha == "preserve"
        )
    ):
        return data

    pixels = decode_image(data, width, height, source_format)

    if alpha == "discard":
        pixels = bytearray(pixels)

        for i in range(3, len(pixels), 4):
            pixels[i] = 255

        pixels = bytes(pixels)

    if dds_format == "rgba":
        return pixels

    if dds_format in ("dxt1", "dxt3", "dxt5"):
        return _encode_compressed(
            pixels,
            width,
            height,
            dds_format,
            alpha,
        )

    raise ValueError(f"Unsupported DDS format: {dds_format}")