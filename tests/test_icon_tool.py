# SPDX-License-Identifier: GPL-2.0-or-later
import importlib.util
import pathlib
import struct
import tempfile
import unittest
import zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('icotool', ROOT / 'tools/icon-tools/icotool.py')
icotool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(icotool)


def png(size):
    def chunk(name, data):
        return struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress((b'\0' + b'\xff\0\0\xff' * size) * size)) + chunk(b'IEND', b''))


class IconToolTests(unittest.TestCase):
    def test_ecm_invocation_retains_every_png_including_raw(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            sizes = (24, 32, 48, 64, 128, 1024)
            paths = [root / f'{size}-locked.png' for size in sizes]
            for size, path in zip(sizes, paths):
                path.write_bytes(png(size))
            output = root / 'locked.ico'
            icotool.main(['-c', '-o', str(output), *map(str, paths[:-1]), '-r', str(paths[-1])])
            data = output.read_bytes()
            self.assertEqual(struct.unpack_from('<HHH', data), (0, 1, len(paths)))
            for index, (size, path) in enumerate(zip(sizes, paths)):
                width, height, _, _, _, _, length, offset = struct.unpack_from('<BBBBHHII', data, 6 + 16 * index)
                self.assertEqual((width, height), (size, size) if size < 256 else (0, 0))
                self.assertEqual(data[offset:offset + length], path.read_bytes())

    def test_invalid_png_fails_without_writing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source, output = pathlib.Path(directory, 'bad.png'), pathlib.Path(directory, 'bad.ico')
            source.write_bytes(b'\x89PNG\r\n\x1a\n')
            with self.assertRaises(ValueError):
                icotool.main(['-c', '-o', str(output), str(source)])
            self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
