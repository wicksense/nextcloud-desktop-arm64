# SPDX-License-Identifier: GPL-2.0-or-later
import importlib.util
import json
import pathlib
import re
import struct
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
from pe_audit import ARM64, ARM64X, PE, audit


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


discovery = load('discovery', 'scripts/check-upstream.py')
crt_selection = load('crt_selection', 'scripts/prune-unused-crt.py')


def image(machine=ARM64, name=None, delay=False):
    data = bytearray(1536)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 0x3C, 128)
    data[128:132] = b'PE\0\0'
    struct.pack_into('<HH', data, 132, machine, 1)
    struct.pack_into('<H', data, 148, 240)
    optional = 152
    struct.pack_into('<H', data, optional, 0x20B)
    struct.pack_into('<I', data, optional + 16, 4096)
    struct.pack_into('<Q', data, optional + 24, 0x140000000)
    struct.pack_into('<I', data, optional + 60, 512)
    struct.pack_into('<I', data, optional + 108, 16)
    struct.pack_into('<IIII', data, 400, 1024, 4096, 1024, 512)
    struct.pack_into('<I', data, 428, 0x60000020)
    if name:
        if delay:
            struct.pack_into('<II', data, optional + 112 + 13 * 8, 4096, 64)
            struct.pack_into('<II', data, 512, 1, 4224)
        else:
            struct.pack_into('<II', data, optional + 112 + 8, 4096, 40)
            struct.pack_into('<IIIII', data, 512, 4352, 0, 0, 4224, 4368)
        encoded = name.encode() + b'\0'
        data[640:640 + len(encoded)] = encoded
    return bytes(data)


class ArchitectureTests(unittest.TestCase):
    def test_data_only_requires_no_entry_no_executable_sections_no_imports_or_callbacks(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory, 'data.dll')
            data = bytearray(image())
            struct.pack_into('<I', data, 152 + 16, 0)
            struct.pack_into('<I', data, 428, 0x40000040)
            struct.pack_into('<H', data, 152 + 70, 0x0160)
            path.write_bytes(data)
            self.assertFalse(audit(directory, require_mitigations=True)[0]['mitigations']['cfgApplicable'])
            for offset, value in [(152 + 16, 4096), (428, 0x60000020), (152 + 112 + 9 * 8, 4096), (152 + 112 + 14 * 8, 4096)]:
                changed = bytearray(data)
                struct.pack_into('<I', changed, offset, value)
                path.write_bytes(changed)
                with self.assertRaisesRegex(ValueError, 'Control Flow Guard'):
                    audit(directory, require_mitigations=True)

    def test_mitigation_policy_requires_every_flag(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory, 'client.dll')
            data = bytearray(image())
            struct.pack_into('<H', data, 152 + 70, 0x4160)
            path.write_bytes(data)
            self.assertTrue(audit(directory, require_mitigations=True)[0]['mitigations']['cfg'])
            struct.pack_into('<H', data, 152 + 70, 0x0160)
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'Control Flow Guard'):
                audit(directory, require_mitigations=True)
            for flags in (0x4140, 0x4120, 0x4060):
                struct.pack_into('<H', data, 152 + 70, flags)
                path.write_bytes(data)
                with self.assertRaisesRegex(ValueError, 'ASLR/DEP'):
                    audit(directory, require_mitigations=True)

    def test_machine_from_header(self):
        self.assertEqual(PE(image()).machine, ARM64)

    def test_normal_and_delay_imports(self):
        for delay in (False, True):
            self.assertEqual(PE(image(name='Qt6Core.dll', delay=delay)).imports(), ['qt6core.dll'])

    def test_truncated_and_out_of_bounds_header(self):
        for data in (b'', b'MZ', image()[:160]):
            with self.assertRaises(ValueError):
                PE(data)

    def test_out_of_bounds_import_rva(self):
        data = bytearray(image(name='normal.dll'))
        struct.pack_into('<I', data, 524, 0xFFFFFFFF)
        with self.assertRaises(ValueError):
            PE(data).imports()

    def test_path_traversal_import(self):
        with self.assertRaises(ValueError):
            PE(image(name='../malicious.dll')).imports()

    def test_x64_rejected_despite_arm64_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            pathlib.Path(directory, 'native-arm64.exe').write_bytes(image(machine=0x8664))
            with self.assertRaisesRegex(ValueError, 'Architecture mismatch'):
                audit(directory)

    def test_arm64x_requires_explicit_exception(self):
        with tempfile.TemporaryDirectory() as directory:
            pathlib.Path(directory, 'vcruntime140.dll').write_bytes(image(machine=ARM64X))
            with self.assertRaises(ValueError):
                audit(directory)
            self.assertEqual(len(audit(directory, arm64x=['vcruntime140.dll'])), 1)

    def test_missing_delay_import_is_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            (root / 'app.exe').write_bytes(image(name='missing.dll', delay=True))
            system = root / 'system'
            system.mkdir()
            with self.assertRaisesRegex(ValueError, 'Missing import'):
                audit(root, system)
            (root / 'missing.dll').write_bytes(image())
            self.assertEqual(len(audit(root, system)), 2)

    def test_windows_drv_import_and_architecture_are_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            payload, system = root / 'payload', root / 'system'
            payload.mkdir()
            system.mkdir()
            (payload / 'client.exe').write_bytes(image(name='winspool.drv'))
            with self.assertRaises(ValueError):
                audit(payload, system)
            (system / 'winspool.drv').write_bytes(image())
            self.assertEqual(audit(payload, system)[0]['imports'], ['winspool.drv'])
            (payload / 'bad.drv').write_bytes(image(machine=0x8664))
            with self.assertRaises(ValueError):
                audit(payload, system)

    def test_non_library_import_extension_is_rejected(self):
        with self.assertRaises(ValueError):
            PE(image(name='unexpected.txt')).imports()

    def test_empty_tree_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                audit(directory)


class CrtSelectionTests(unittest.TestCase):
    def fixture(self, root, machine):
        root = pathlib.Path(root)
        payload, supplier = root / 'payload', root / 'supplier'
        payload.mkdir()
        supplier.mkdir()
        source = supplier / 'vcruntime140_1.dll'
        source.write_bytes(image(machine=machine))
        (payload / source.name).write_bytes(source.read_bytes())
        (payload / 'app.exe').write_bytes(image())
        return payload, source

    def test_only_unused_x64_compatibility_file_is_omitted(self):
        with tempfile.TemporaryDirectory() as root:
            payload, source = self.fixture(root, 0x8664)
            self.assertTrue(crt_selection.prune(payload, source)['omitted'])
            self.assertTrue(source.exists())
            self.assertEqual(len(audit(payload)), 1)

    def test_native_compatibility_runtime_is_retained(self):
        for machine in (ARM64, ARM64X):
            with tempfile.TemporaryDirectory() as root:
                payload, source = self.fixture(root, machine)
                self.assertFalse(crt_selection.prune(payload, source)['omitted'])
                self.assertTrue((payload / source.name).exists())

    def test_required_normal_or_delayed_import_fails_closed(self):
        for delay in (False, True):
            with tempfile.TemporaryDirectory() as root:
                payload, source = self.fixture(root, 0x8664)
                (payload / 'app.exe').write_bytes(image(name=source.name, delay=delay))
                with self.assertRaisesRegex(ValueError, 'Required x64 CRT'):
                    crt_selection.prune(payload, source)
                self.assertTrue((payload / source.name).exists())

    def test_literal_dynamic_reference_fails_closed(self):
        for encoding in ('ascii', 'utf-16le'):
            with tempfile.TemporaryDirectory() as root:
                payload, source = self.fixture(root, 0x8664)
                (payload / 'app.exe').write_bytes(image() + source.name.upper().encode(encoding))
                with self.assertRaises(ValueError):
                    crt_selection.prune(payload, source)

    def test_mismatched_source_fails_closed(self):
        with tempfile.TemporaryDirectory() as root:
            payload, source = self.fixture(root, 0x8664)
            source.write_bytes(source.read_bytes() + b'changed')
            with self.assertRaisesRegex(ValueError, 'differs'):
                crt_selection.prune(payload, source)


class MaintenanceTests(unittest.TestCase):
    def test_prereleases_drafts_and_special_tags_ignored(self):
        releases = [{'tag_name': tag, 'prerelease': pre, 'draft': draft} for tag, pre, draft in [
            ('v35.0.5', False, False), ('v36.0.0', True, False), ('v40.0.0', False, True),
            ('v35.0.4_DO_NOT_USE', False, False), ('v35.0.6-rc1', False, False),
            ('v9.9.9', False, False), ('v35.0.6', False, False)]]
        self.assertEqual(discovery.stable_release(releases)['tag_name'], 'v35.0.6')

    def test_empty_release_list(self):
        self.assertIsNone(discovery.stable_release([]))


class RepositoryPolicyTests(unittest.TestCase):
    def test_action_refs_are_immutable(self):
        for file in (ROOT / '.github/workflows').glob('*.yml'):
            for uses in re.findall(r'uses:\s*(\S+)', file.read_text()):
                self.assertTrue(uses == './tools/dependency-build' or uses.startswith('./.github/workflows/') or re.fullmatch(r'actions/[a-z-]+@[a-f0-9]{40}', uses), uses)

    def test_patch_digest_and_application_boundary(self):
        import hashlib
        manifest = json.loads((ROOT / 'patches/manifest.json').read_text())
        actual = set()
        for patch in manifest['patches']:
            path = ROOT / patch['path']
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), patch['sha256'])
            actual.add(path.relative_to(ROOT).as_posix())
            targets = re.findall(r'^\+\+\+ b/(.+)$', path.read_text(), re.M)
            self.assertTrue(targets)
            if patch['target'] == 'nextcloud':
                for target in targets:
                    self.assertTrue(target.startswith('admin/win/') or target == 'src/libsync/vfs/cfapi/shellext/CMakeLists.txt' or
                                    (patch['path'] == 'patches/nextcloud/0004-date-boundaries-utc.patch' and
                                     target == 'src/gui/filedetails/datefieldbackend.cpp') or
                                    (patch['path'] == 'patches/nextcloud/0005-legacy-cipher-boundaries.patch' and
                                     target in ('src/libsync/clientsideencryption.cpp', 'test/testclientsideencryption.cpp')), target)
        self.assertEqual(actual, {p.relative_to(ROOT).as_posix() for p in (ROOT / 'patches').glob('*/*.patch')})

    def test_qt_version_consistent_across_dependency_closure(self):
        lock = json.loads((ROOT / 'config/versions.json').read_text())
        manifest = json.loads((ROOT / 'config/vcpkg.json').read_text())
        overrides = {p['name']: p['version'] for p in manifest['overrides']}
        for name in ('qtbase', 'qtdeclarative', 'qttools', 'qtlanguageserver', 'qtsvg', 'qtwebsockets', 'qtshadertools', 'qthttpserver', 'qt5compat'):
            self.assertEqual(overrides[name], lock['qt']['version'])
        self.assertEqual(manifest['builtin-baseline'], lock['vcpkg']['commit'])
        self.assertFalse(lock['policy']['updater'])
        self.assertTrue(lock['policy']['binaryCache'])

    def test_required_qt_features_preserve_upstream_startup_and_graphics(self):
        manifest = json.loads((ROOT / 'config/vcpkg.json').read_text())
        qt = next(p for p in manifest['dependencies'] if isinstance(p, dict) and p['name'] == 'qtbase')
        self.assertTrue({'sessionmanager', 'opengl', 'async-io'} <= set(qt['features']))
        preflight = (ROOT / 'tools/qt-preflight/main.cpp').read_text()
        self.assertIn('app.isSessionRestored()', preflight)


if __name__ == '__main__':
    unittest.main()
