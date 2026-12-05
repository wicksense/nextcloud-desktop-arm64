# SPDX-License-Identifier: GPL-2.0-or-later
import importlib.util
import hashlib
import io
import json
import os
import pathlib
import sys
import tarfile
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build_inventory

spec = importlib.util.spec_from_file_location('checkpoint', ROOT / 'scripts/checkpoint.py')
checkpoint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checkpoint)
spec = importlib.util.spec_from_file_location('completed_packages', ROOT / 'scripts/verify-dependency-packages.py')
completed_packages = importlib.util.module_from_spec(spec)
spec.loader.exec_module(completed_packages)
spec = importlib.util.spec_from_file_location('make_evidence', ROOT / 'scripts/make-evidence.py')
make_evidence = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_evidence)


class SourceResourceTests(unittest.TestCase):
    def test_captured_meson_sbom_requires_the_separately_listed_notice(self):
        captured = json.loads((ROOT / 'tests/fixtures/meson-source-resources.json').read_text())
        self.assertEqual([p['name'] for p in captured['packages']],
                         ['meson-1.12.1-COPYING', 'meson-1.12.1.tar.gz'])
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            supplier = root / 'deps/arm64-native/share/vcpkg-tool-meson/vcpkg.spdx.json'
            supplier.parent.mkdir(parents=True)
            supplier.write_text(json.dumps(captured))
            with self.assertRaisesRegex(ValueError, 'meson-1.12.1-COPYING'):
                make_evidence.source_materials(root, [supplier])

    def fixture(self, root, contents=b'license notice\n'):
        supplier = root / 'deps/arm64-native/share/meson/vcpkg.spdx.json'
        supplier.parent.mkdir(parents=True)
        checksum = hashlib.sha512(contents).hexdigest()
        supplier.write_text(json.dumps({'packages': [{'name': 'meson-COPYING',
            'downloadLocation': 'https://example.invalid/pinned/COPYING',
            'checksums': [{'algorithm': 'SHA512', 'checksumValue': checksum}]}]}))
        return supplier, checksum

    def test_exact_archived_notice_is_retained_inside_source_bundle_downloads(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            supplier, checksum = self.fixture(root)
            (root / 'downloads').mkdir()
            with tarfile.open(root / 'downloads/meson.tar.gz', 'w:gz') as archive:
                entry = tarfile.TarInfo('meson/COPYING')
                entry.size = len(b'license notice\n')
                archive.addfile(entry, io.BytesIO(b'license notice\n'))
            materials = make_evidence.source_materials(root, [supplier])
            self.assertEqual(len(materials), 1)
            record = materials[0]
            self.assertEqual(record['sha512'], checksum)
            self.assertEqual(record['retainedFrom'], 'downloads/meson.tar.gz!meson/COPYING')
            self.assertEqual(record['path'], 'downloads/supplier-resources/' + checksum)
            self.assertEqual((root / record['path']).read_bytes(), b'license notice\n')

    def test_same_name_wrong_bytes_and_missing_resources_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            supplier, _ = self.fixture(root)
            (supplier.parent / 'copyright').write_bytes(b'altered license notice\n')
            (root / 'downloads').mkdir()
            with zipfile.ZipFile(root / 'downloads/source.zip', 'w') as archive:
                archive.writestr('meson/COPYING', b'altered license notice\n')
            with self.assertRaisesRegex(ValueError, 'Missing corresponding source'):
                make_evidence.source_materials(root, [supplier])

    def test_zip_notice_is_matched_by_digest_without_extracting_member_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            supplier, _ = self.fixture(root)
            (root / 'downloads').mkdir()
            with zipfile.ZipFile(root / 'downloads/source.zip', 'w') as archive:
                archive.writestr('../outside/COPYING', b'license notice\n')
            record = make_evidence.source_materials(root, [supplier])[0]
            self.assertEqual((root / record['path']).read_bytes(), b'license notice\n')
            self.assertFalse((root / 'outside').exists())

    def test_existing_verified_archive_needs_no_supplement(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            supplier, _ = self.fixture(root)
            (root / 'downloads').mkdir()
            (root / 'downloads/source.tar.gz').write_bytes(b'license notice\n')
            record = make_evidence.source_materials(root, [supplier])[0]
            self.assertEqual(record['path'], 'downloads/source.tar.gz')
            self.assertNotIn('retainedFrom', record)

    def test_invalid_resource_digest_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            supplier, _ = self.fixture(root)
            document = json.loads(supplier.read_text())
            document['packages'][0]['checksums'][0]['checksumValue'] = '../../outside'
            supplier.write_text(json.dumps(document))
            with self.assertRaisesRegex(ValueError, 'Invalid source-resource SHA-512'):
                make_evidence.source_materials(root, [supplier])


class CompilationEvidenceTests(unittest.TestCase):
    def test_every_captured_package_matches_exact_name_version_and_features(self):
        fixtures = json.loads((ROOT / 'tests/fixtures/vcpkg-completion-records.json').read_text())
        self.assertEqual(len(fixtures['records']), 24)
        for item in fixtures['records']:
            self.assertTrue(completed_packages.compilation_receipt(item['line'], item['core'], item['features']))
            self.assertFalse(completed_packages.compilation_receipt('Failed: ' + item['line'], item['core'], item['features']))
            self.assertFalse(completed_packages.compilation_receipt(item['line'].replace(':arm64-native@', ':x64-windows@'), item['core'], item['features']))
            altered = dict(item['core'], Version='0.0.0')
            self.assertFalse(completed_packages.compilation_receipt(item['line'], altered, item['features']))

    def test_actual_vcpkg_feature_and_port_version_records(self):
        transcript = ('2026-12-05T15:16:11Z Completed submission of sqlite3[core,json1]:arm64-native@3.54.1 to 1 binary cache(s) in 644 ms\n'
                      '2026-12-05T15:16:57Z Completed submission of pcre2[core,jit,platform-default-features]:arm64-native@10.49#3 to 1 binary cache(s) in 477 ms\n')
        sqlite = {'Package':'sqlite3','Version':'3.54.1'}
        self.assertTrue(completed_packages.compilation_receipt(transcript, sqlite, ['json1']))
        self.assertFalse(completed_packages.compilation_receipt(transcript, sqlite, []))
        self.assertFalse(completed_packages.compilation_receipt(transcript.replace('Completed submission', 'Failed submission'), sqlite, ['json1']))
        pcre = {'Package':'pcre2','Version':'10.49','Port-Version':'3'}
        self.assertTrue(completed_packages.compilation_receipt(transcript, pcre, ['jit','platform-default-features']))
        pcre['Port-Version'] = '2'
        self.assertFalse(completed_packages.compilation_receipt(transcript, pcre, ['jit','platform-default-features']))


class ArchiveIntegrityTests(unittest.TestCase):
    def test_archive_rejects_inputs_changed_during_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            work = root / 'workspace';work.mkdir()
            first = work / 'a.txt';first.write_bytes(b'original')
            (work / 'b.txt').write_bytes(b'later')
            original = checkpoint.checkpoint_filter
            def changing_filter(info):
                if info.name.endswith('b.txt'):
                    first.write_bytes(b'changed!')
                    os.utime(first, (1, 1))
                return original(info)
            with mock.patch.object(checkpoint, 'checkpoint_filter', side_effect=changing_filter):
                with self.assertRaisesRegex(ValueError, 'changed while archiving'):
                    checkpoint.archive_workspace(work, root / 'checkpoint.tar.gz')

    def test_production_restore_requires_attestation_before_extracting(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            statement = root / 'statement.json'
            statement.write_text(json.dumps({'identity': {'repository': 'owner/repo',
                'commit': 'a' * 40, 'run': 1}}))
            with mock.patch.object(checkpoint.cache, 'GitHub'), \
                 mock.patch.object(checkpoint, 'verify_run'), \
                 mock.patch.object(checkpoint.proof, 'verify_attestation', side_effect=ValueError('Bad signature')), \
                 mock.patch.object(checkpoint, 'extract_checked_archive') as extract:
                with self.assertRaisesRegex(ValueError, 'Bad signature'):
                    checkpoint.restore(statement, root / 'bundle.json', root / 'archive.tar.gz', root / 'destination')
                extract.assert_not_called()
            self.assertFalse((root / 'destination').exists())

    def test_real_archive_backend_roundtrip_preserves_bytes_and_required_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            work = root / 'workspace with space'
            for name in ['desktop/.git/HEAD', 'client-build/test.exe', 'downloads/source.tar.gz',
                         'deps/vcpkg/status', 'wix-packages/native.bin', 'logs/compiled-checkpoint.json',
                         'vcpkg/buildtrees/redundant', 'vcpkg/packages/redundant', 'deep/日本語-é.txt']:
                path = work / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(('fixture ' + name).encode())
            archive = root / 'checkpoint.tar.gz'
            checksum = checkpoint.archive_workspace(work, archive)
            restored = root / 'restored'
            checkpoint.extract_checked_archive(archive, restored, checksum)
            self.assertFalse((restored / 'vcpkg/buildtrees').exists())
            self.assertFalse((restored / 'vcpkg/packages').exists())
            for path in work.rglob('*'):
                relative = path.relative_to(work)
                if path.is_file() and checkpoint.checkpoint_filter(tarfile.TarInfo(relative.as_posix())):
                    self.assertEqual((restored / relative).read_bytes(), path.read_bytes())

    def test_real_backend_rejects_changed_digest_before_creating_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            work = root / 'workspace';work.mkdir()
            (work / 'file').write_bytes(b'original data')
            archive = root / 'checkpoint.tar.gz'
            checkpoint.archive_workspace(work, archive)
            with self.assertRaisesRegex(ValueError, 'signed digest'):
                checkpoint.extract_checked_archive(archive, root / 'destination', '0' * 64)
            self.assertFalse((root / 'destination').exists())

    def test_archive_output_cannot_be_inside_source_workspace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            with self.assertRaisesRegex(ValueError, 'outside'):
                checkpoint.archive_workspace(root, root / 'self.tar.gz')

    def test_real_backend_rejects_unsafe_members_before_extracting_any_file(self):
        for unsafe in ['../escape', 'C:/outside', '/absolute']:
            with tempfile.TemporaryDirectory() as directory:
                root = pathlib.Path(directory)
                archive = root / 'unsafe.tar.gz'
                with tarfile.open(archive, 'w:gz') as out:
                    first = tarfile.TarInfo('ordinary');first.size=1
                    out.addfile(first, io.BytesIO(b'x'))
                    out.addfile(tarfile.TarInfo(unsafe), io.BytesIO())
                with self.assertRaises(ValueError):
                    checkpoint.extract_checked_archive(archive, root / 'destination', checkpoint.cache.sha256(archive))
                self.assertFalse((root / 'destination').exists())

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
