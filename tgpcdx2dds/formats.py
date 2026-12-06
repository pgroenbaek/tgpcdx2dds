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

TGPCDX_FORMATS = {
    "HC_IMAGE_FORMAT_COL888": {
        "bytes_per_pixel": 4,
        "default_order": "BGRA",
    },
    "HC_IMAGE_FORMAT_COLA8888": {
        "bytes_per_pixel": 4,
        "default_order": "BGRA",
    },
    "HC_IMAGE_FORMAT_COMPRESSED": {
        "block_size": 8,
        "dds_type": "DXT1",
        "color_offset": 0,
    },
    "HC_IMAGE_FORMAT_COMPRESSED_EXPL_ALPHA": {
        "block_size": 16,
        "dds_type": "DXT3",
        "color_offset": 8,
    },
    "HC_IMAGE_FORMAT_COMPRESSED_INTERP_ALPHA": {
        "block_size": 16,
        "dds_type": "DXT5",
        "color_offset": 8,
    },
}

DDS_FORMATS = {
    "dxt1": {
        "fourcc": "DXT1",
        "block_size": 8,
    },
    "dxt3": {
        "fourcc": "DXT3",
        "block_size": 16,
    },
    "dxt5": {
        "fourcc": "DXT5",
        "block_size": 16,
    },
    "rgba": {
        "fourcc": None,
        "block_size": None,
    },
}