#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Bundle existing PNG images into a Windows Vista+ multi-resolution ICO."""
import argparse
import pathlib
import struct


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('-c', '--create', action='store_true', required=True)
    parser.add_argument('-r', '--raw', action='store_true')
    parser.add_argument('-o', '--output', required=True)
    parser.add_argument('images', nargs='+')
    args = parser.parse_args()
    images = []
    for name in args.images:
        data = pathlib.Path(name).read_bytes()
        if data[:8] != b'\x89PNG\r\n\x1a\n' or data[12:16] != b'IHDR':
            raise ValueError(f'Invalid PNG: {name}')
        width, height = struct.unpack_from('>II', data, 16)
        if 0 < width <= 256 and 0 < height <= 256:
            images.append((width, height, data))
    if not images:
        raise ValueError('No ICO-compatible PNG images')
    offset = 6 + 16 * len(images)
    directory, payload = bytearray(), bytearray()
    for width, height, data in images:
        directory.extend(struct.pack('<BBBBHHII', width % 256, height % 256, 0, 0, 1, 32, len(data), offset))
        payload.extend(data)
        offset += len(data)
    pathlib.Path(args.output).write_bytes(struct.pack('<HHH', 0, 1, len(images)) + directory + payload)


if __name__ == '__main__':
    main()
