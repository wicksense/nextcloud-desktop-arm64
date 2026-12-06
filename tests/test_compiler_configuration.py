# SPDX-License-Identifier: GPL-2.0-or-later
import json
import pathlib
import struct
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from compiler_configuration import inspect, require
from pe_audit import PE, audit
from test_security_boundaries import image


class CompilerConfigurationTests(unittest.TestCase):
    def fixture(self, directory):
        root = pathlib.Path(directory)
        original = json.loads((ROOT / 'tests/fixtures/compiler-baseline-flags.json').read_text())['cacheFlags']
        # The five INIT fragments result in the defaults PLUS CFG, not a new
        # hand-written set of substitutes. Other configuration flags stay exact.
        for family in ('C', 'CXX', 'EXE_LINKER', 'SHARED_LINKER', 'MODULE_LINKER'):
            original['CMAKE_' + family + '_FLAGS'] += ' /guard:cf'
        (root / 'CMakeCache.txt').write_text('\n'.join(f'{k}:STRING={v}' for k, v in original.items()))
        captured = json.loads((ROOT / 'tests/fixtures/compiler-generated-baseline.json').read_text())
        rows = []
        for name, data in captured['compileTargets'].items():
            source = f'D:/a/_temp/nc/source with spaces/{name}.cpp'
            rows.append({'file': source, 'directory': str(root),
                         'command': f'"C:/Program Files/MSVC/cl.exe" {data["flags"]} /guard:cf /FoCMakeFiles\\{name}.dir\\main.cpp.obj /c "{source}"'})
        (root / 'compile_commands.json').write_text(json.dumps(rows))
        links = '\n'.join('cmd.exe /C "C:/Program Files/MSVC/link.exe" ' + v['linkFlags'] + ' /guard:cf'
                          for v in captured['linkTargets'].values())
        return root, rows, links

    def test_captured_ninja_flags_cover_all_application_shell_and_helper_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            root, rows, links = self.fixture(directory)
            result = inspect(root, links, application=True)
            self.assertEqual(result['compilationCommands'], 9)
            self.assertEqual(len(result['baselineDifferences']), 5)

    def test_loss_of_each_default_cache_family_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root, _, links = self.fixture(directory)
            original = (root / 'CMakeCache.txt').read_text()
            for flag in ('/EHsc', '/GR', '/DWIN32', '/D_WINDOWS', '/O2', '/Ob2', '/DNDEBUG', '/machine:ARM64', '/INCREMENTAL:NO'):
                (root / 'CMakeCache.txt').write_text(original.replace(flag, ''))
                with self.subTest(flag=flag), self.assertRaises(ValueError):
                    inspect(root, links, application=True)

    def test_effective_per_source_override_is_rejected_even_when_cache_is_correct(self):
        with tempfile.TemporaryDirectory() as directory:
            root, rows, links = self.fixture(directory)
            for target in rows:
                original = target['command']
                for flag in ('/EHsc', '/GR', '/guard:cf'):
                    target['command'] = original.replace(flag, '')
                    (root / 'compile_commands.json').write_text(json.dumps(rows))
                    with self.subTest(target=target['file'], flag=flag), self.assertRaises(ValueError):
                        inspect(root, links, application=True)
                target['command'] = original

    def test_conflicting_overrides_and_missing_link_cfg_fail(self):
        for override in ('/EHsc-', '/EHa', '/GR-', '/guard:cf-', '/GS-', '/D_HAS_EXCEPTIONS=0'):
            with self.subTest(override=override), self.assertRaises(ValueError):
                require('/EHsc /GR /guard:cf ' + override, ['EHsc', 'GR', 'guard:cf'], 'fixture')
        with tempfile.TemporaryDirectory() as directory:
            root, _, links = self.fixture(directory)
            with self.assertRaises(ValueError):
                inspect(root, links.replace('/guard:cf', ''), application=True)


def exception_image(extended=False, bad_rva=False):
    data = bytearray(image())
    # Existing fixture section maps RVA 0x1000 to file offset 0x200.
    struct.pack_into('<II', data, 152 + 112 + 3 * 8, 0x1000, 8)
    struct.pack_into('<II', data, 512, 0x1100, 0x1200)
    # X=1, E=1. One word of unwind code, or an extended count word.
    header = (1 << 20) | (1 << 21) | (0 if extended else 1 << 27)
    struct.pack_into('<I', data, 1024, header)
    if extended:
        struct.pack_into('<I', data, 1028, 1 << 16)
    handler = 1036 if extended else 1032
    struct.pack_into('<I', data, handler, 0xFFFFFFFF if bad_rva else 0x1100)
    return bytes(data)


class ExceptionMetadataTests(unittest.TestCase):
    def test_cxx_handler_import_thunk_and_cfg_instrumentation(self):
        data = bytearray(exception_image())
        struct.pack_into('<II', data, 152 + 112 + 8, 0x1080, 40)
        struct.pack_into('<IIIII', data, 640, 0x1100, 0, 0, 0x1180, 0x1110)
        struct.pack_into('<QQ', data, 768, 0x1160, 0)
        symbol = b'__CxxFrameHandler3\0'
        data[866:866 + len(symbol)] = symbol
        struct.pack_into('<I', data, 1032, 0x1140)
        struct.pack_into('<III', data, 832, 0x90000010, 0xF9400000 | (34 << 10) | (16 << 5) | 16, 0xD61F0200)
        self.assertEqual(PE(bytes(data)).arm64_exceptions()['cxxHandlerRecords'], 1)
        struct.pack_into('<II', data, 152 + 112 + 10 * 8, 0x1240, 148)
        struct.pack_into('<I', data, 1088, 148)
        struct.pack_into('<Q', data, 1088 + 112, 0x140001100)
        struct.pack_into('<Q', data, 1088 + 136, 3)
        struct.pack_into('<I', data, 1088 + 144, 0x500)
        self.assertTrue(PE(bytes(data)).cfg_metadata()['instrumented'])
        self.assertEqual(PE(bytes(data)).cfg_metadata()['functionCount'], 3)

    def test_normal_and_extended_xdata_layout(self):
        for extended in (False, True):
            self.assertEqual(PE(exception_image(extended)).arm64_exceptions(),
                             {'functionRecords': 1, 'languageHandlerRecords': 1, 'cxxHandlerRecords': 0})

    def test_bad_handler_directory_and_unwind_version_are_rejected(self):
        with self.assertRaises(ValueError):
            PE(exception_image(bad_rva=True)).arm64_exceptions()
        for offset, value in ((152 + 112 + 3 * 8 + 4, 7), (1024, (1 << 18))):
            data = bytearray(exception_image())
            struct.pack_into('<I', data, offset, value)
            with self.assertRaises(ValueError):
                PE(data).arm64_exceptions()

    def test_required_image_and_missing_cxx_metadata_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            pathlib.Path(directory, 'probe.dll').write_bytes(image())
            for filename in ('probe.dll', 'missing.dll'):
                with self.assertRaises(ValueError):
                    audit(directory, require_cxx_unwind=[filename])

    def test_truncated_cfg_load_config_does_not_claim_instrumentation(self):
        data = bytearray(image())
        struct.pack_into('<II', data, 152 + 112 + 10 * 8, 0x1100, 147)
        self.assertIsNone(PE(data).cfg_metadata())


if __name__ == '__main__':
    unittest.main()
