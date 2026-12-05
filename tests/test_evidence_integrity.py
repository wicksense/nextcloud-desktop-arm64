# SPDX-License-Identifier: GPL-2.0-or-later
import importlib.util
import json
import pathlib
import sys
import tarfile
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build_inventory

spec = importlib.util.spec_from_file_location('checkpoint', ROOT / 'scripts/checkpoint.py')
checkpoint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checkpoint)


class ArchiveIntegrityTests(unittest.TestCase):
    def entry(self, name, link=None):
        item = tarfile.TarInfo(name)
        if link is not None:
            item.type = tarfile.SYMTYPE
            item.linkname = link
        return item

    def test_safe_relative_source_link(self):
        checkpoint.validate_members([self.entry('desktop/header.h'), self.entry('desktop/mac/header.h', '../header.h')])

    def test_traversal_absolute_special_members_and_link_chains_fail(self):
        cases = [[self.entry('../outside')], [self.entry('/absolute')],
                 [self.entry('C:/drive')], [self.entry('a', 'b'), self.entry('b', 'a')],
                 [self.entry('a', '.'), self.entry('escape', 'a/../outside')]]
        special = self.entry('fifo');special.type = tarfile.FIFOTYPE
        cases.append([special])
        for case in cases:
            with self.assertRaises(ValueError):
                checkpoint.validate_members(case)

    def test_duplicate_casefolded_destination_fails(self):
        with self.assertRaises(ValueError):
            checkpoint.validate_members([self.entry('app.dll'), self.entry('APP.dll')])


class InventoryIntegrityTests(unittest.TestCase):
    def fixture(self, root):
        for folder in ['payload', 'deps/vcpkg/info', 'deps/arm64-native/bin',
                       'deps/arm64-native/share/synthetic', 'libp11/src', 'logs']:
            (root / folder).mkdir(parents=True)
        (root / 'deps/vcpkg/status').write_text('Package: synthetic\nVersion: 1.0\nArchitecture: arm64-native\nAbi: ' + 'a' * 64 + '\nStatus: install ok installed\n')
        (root / 'deps/arm64-native/share/synthetic/vcpkg.spdx.json').write_text('{"packages":[]}')
        (root / 'logs/microsoft-suppliers.json').write_text('[]')
        for name in ['libp11.dll','pkcs11.dll','pkcs11prov.dll']:
            (root / 'libp11/src' / name).write_bytes(b'synthetic ' + name.encode())
        source = {'version':'35.0.5','repository':'https://github.com/nextcloud/desktop.git','commit':'b'*40}
        lock = {'libp11':{'version':'0.4.21','sha256':'c'*64,'url':'https://example.invalid/source.tar.gz'},
                'wix':{'version':'5.0.2','packages':[]}}
        return source, lock

    def test_unowned_or_modified_runtime_fails_and_exact_port_bytes_resolve(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            source, lock = self.fixture(root)
            binary = root / 'payload/runtime.dll';binary.write_bytes(b'synthetic runtime')
            with self.assertRaisesRegex(ValueError, 'Unresolved runtime provenance'):
                build_inventory.collect(root, source, lock)
            dependency = root / 'deps/arm64-native/bin/runtime.dll';dependency.write_bytes(binary.read_bytes())
            (root / 'deps/vcpkg/info/synthetic_1.0_arm64-native.list').write_text('arm64-native/bin/runtime.dll\n')
            bom, ownership = build_inventory.collect(root, source, lock)
            self.assertEqual(ownership[0]['components'], ['vcpkg:synthetic'])
            refs = {c['bom-ref'] for c in bom['components']}
            for edge in bom['dependencies']:
                self.assertIn(edge['ref'], refs)
                self.assertTrue(set(edge['dependsOn']) <= refs)
            binary.write_bytes(b'changed runtime')
            with self.assertRaisesRegex(ValueError, 'Unresolved runtime provenance'):
                build_inventory.collect(root, source, lock)

    def test_supplier_sbom_is_required_for_every_installed_port(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            source, lock = self.fixture(root)
            (root / 'deps/arm64-native/share/synthetic/vcpkg.spdx.json').unlink()
            with self.assertRaisesRegex(ValueError, 'Missing supplier SBOM'):
                build_inventory.collect(root, source, lock)


if __name__ == '__main__':
    unittest.main()
