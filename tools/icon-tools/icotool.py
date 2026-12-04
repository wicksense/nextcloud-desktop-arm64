#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Bundle existing PNG images into a Windows Vista+ multi-resolution ICO."""
import argparse
import pathlib
import struct


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('-c', '--create', action='store_true', required=True)
    # ECM passes the largest PNG as an option argument, after the other files.
    parser.add_argument('-r', '--raw', action='append', default=[], metavar='PNG')
    parser.add_argument('-o', '--output', required=True)
    parser.add_argument('images', nargs='*')
    args = parser.parse_intermixed_args(argv)
    images = []
    for name in args.images + args.raw:
        data = pathlib.Path(name).read_bytes()
        if len(data) < 33 or data[:8] != b'\x89PNG\r\n\x1a\n' or data[12:16] != b'IHDR':
            raise ValueError(f'Invalid PNG: {name}')
        width, height = struct.unpack_from('>II', data, 16)
        if not width or not height or (name not in args.raw and max(width, height) > 256):
            raise ValueError(f'Invalid icon dimensions: {name}')
        # The directory uses zero for large PNGs; retain the original IHDR and
        # bytes, including ECM's 1024px raw image, without resampling or omission.
        images.append((min(width, 256) % 256, min(height, 256) % 256, data))
    if not images:
        raise ValueError('No ICO-compatible PNG images')
    offset = 6 + 16 * len(images)
    directory, payload = bytearray(), bytearray()
    for width, height, data in images:
        directory.extend(struct.pack('<BBBBHHII', width, height, 0, 0, 1, 32, len(data), offset))
        payload.extend(data)
        offset += len(data)
    pathlib.Path(args.output).write_bytes(struct.pack('<HHH', 0, 1, len(images)) + directory + payload)


if __name__ == '__main__':
    main()
