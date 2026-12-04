# SPDX-License-Identifier: GPL-2.0-or-later
import copy
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest
import urllib.request
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dependency_cache', ROOT / 'scripts/dependency-cache.py')
cache = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cache)


class CacheSecurityTests(unittest.TestCase):
    def test_only_dependency_workflow_default_branch_runs_are_trusted(self):
        good = {'workflow_id': 7, 'head_branch': 'main', 'event': 'workflow_dispatch',
                'head_repository': {'id': 42}, 'head_sha': 'a' * 40, 'pull_requests': []}
        self.assertTrue(cache.trusted_run(good, 7, 42, 'main'))
        for key, value in [('workflow_id', 8), ('head_branch', 'candidate'),
                           ('event', 'pull_request_target'), ('head_repository', {'id': 99}),
                           ('head_sha', 'main'), ('pull_requests', [{'number': 1}])]:
            bad = copy.deepcopy(good)
            bad[key] = value
            self.assertFalse(cache.trusted_run(bad, 7, 42, 'main'), (key, value))

    def test_repository_metadata_endpoint_has_no_trailing_slash(self):
        from unittest.mock import patch, MagicMock
        with patch.dict('os.environ', {'GITHUB_REPOSITORY': 'owner/repo', 'GH_TOKEN': 'synthetic'}):
            client = cache.GitHub()
        response = MagicMock()
        response.__enter__.return_value = io.StringIO('{"id":42}')
        with patch.object(client, 'request', return_value=response) as request:
            self.assertEqual(client.json('')['id'], 42)
            request.assert_called_once_with('https://api.github.com/repos/owner/repo')

    def test_redirect_never_forwards_token_to_blob_host(self):
        request = urllib.request.Request('https://api.github.com/repos/a/b/actions/artifacts/1/zip',
                                         headers={'Authorization': 'Bearer synthetic'})
        redirected = cache.SafeRedirect().redirect_request(request, None, 302, '', {}, 'https://storage.example/file')
        self.assertFalse(redirected.has_header('Authorization'))
        with self.assertRaises(ValueError):
            cache.SafeRedirect().redirect_request(request, None, 302, '', {}, 'http://storage.example/file')

    def test_strict_outer_zip_rejects_path_traversal_and_extra_members(self):
        abi = 'a' * 64
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, 'w') as z:
            z.writestr('CONTROL', f'Package: synthetic\nArchitecture: arm64-native\nAbi: {abi}\n')
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            for names in [[f'../{abi}.zip'], [f'{abi}.zip', 'extra'], ['unexpected.zip']]:
                artifact = root / 'artifact'
                with zipfile.ZipFile(artifact, 'w') as z:
                    for name in names:
                        z.writestr(name, inner.getvalue())
                with self.assertRaises(ValueError):
                    cache.extract_package(artifact, root, abi)
            with zipfile.ZipFile(root / 'artifact', 'w') as z:
                z.writestr(f'{abi}.zip', inner.getvalue())
            result = cache.extract_package(root / 'artifact', root, abi)
            self.assertEqual(result, root / abi[:2] / f'{abi}.zip')
            self.assertEqual(result.read_bytes(), inner.getvalue())

    def test_source_digest_and_package_identity_mismatches_fail(self):
        import hashlib
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            artifact = root / 'artifact'
            source = b'synthetic source bytes'
            with zipfile.ZipFile(artifact, 'w') as z:
                z.writestr('msys2-pkgconf-1~3.0.7-1-any.pkg.tar.zst', source)
            result = cache.extract_source(artifact, root / 'downloads', hashlib.sha256(source).hexdigest())
            self.assertEqual(result.read_bytes(), source)
            with self.assertRaises(ValueError):
                cache.extract_source(artifact, root / 'downloads', '0' * 64)
            inner = io.BytesIO()
            with zipfile.ZipFile(inner, 'w') as z:
                z.writestr('CONTROL', 'Architecture: x64-windows\nAbi: ' + 'a' * 64 + '\n')
            with zipfile.ZipFile(artifact, 'w') as z:
                z.writestr('a' * 64 + '.zip', inner.getvalue())
            with self.assertRaises(ValueError):
                cache.extract_package(artifact, root / 'packages', 'a' * 64)

    def test_client_artifact_namespace_is_not_a_producer_boundary(self):
        config = {'boundaryJob': 'cache-producer-v2', 'legacySnapshots': []}
        run = {'id': 1, 'head_sha': 'a' * 40}
        self.assertEqual(cache.producer_boundary(run, [{'name':'client / build','conclusion':'success'}], config), (False, None))
        self.assertEqual(cache.producer_boundary(run, [{'name':'cache-producer-v2','conclusion':'success'}, {'name':'base','conclusion':'success'}], config), (True, None))
        self.assertEqual(cache.producer_boundary(run, [{'name':'cache-producer-v2','conclusion':'success'}, {'name':'client / build','conclusion':'success'}], config), (False, None))
        config['legacySnapshots'] = [{'run':1, 'commit':'a' * 40, 'before':'2026-12-04T18:00:00Z'}]
        self.assertEqual(cache.producer_boundary(run, [], config), (True, '2026-12-04T18:00:00Z'))
        self.assertTrue(cache.before_cutoff({'created_at':'2026-12-04T17:00:00Z','updated_at':'2026-12-04T17:00:01Z'}, '2026-12-04T18:00:00Z'))
        self.assertFalse(cache.before_cutoff({'created_at':'2026-12-04T18:00:00Z','updated_at':'2026-12-04T18:00:00Z'}, '2026-12-04T18:00:00Z'))
        self.assertFalse(cache.before_cutoff({'created_at':'2026-12-04T17:00:00Z','updated_at':'2026-12-04T19:00:00Z'}, '2026-12-04T18:00:00Z'))

    def test_producer_and_client_are_separate_workflow_runs(self):
        producer = (ROOT / '.github/workflows/build-dependencies.yml').read_text()
        self.assertNotIn('uses: ./.github/workflows/', producer)
        self.assertIn('name: cache-producer-v2', producer)
        client = (ROOT / '.github/workflows/build-after-dependencies.yml').read_text()
        self.assertIn('workflow_run:', client)
        self.assertIn('uses: ./.github/workflows/build-arm64.yml', client)

    def test_application_version_does_not_invalidate_dependency_namespace(self):
        import shutil
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            for folder in ['config', 'patches/dependencies', 'scripts']:
                (root / folder).mkdir(parents=True, exist_ok=True)
            for name in ['config/versions.json', 'config/vcpkg.json', 'config/cache.json',
                         'config/arm64-native.cmake', 'scripts/dependencies.ps1']:
                shutil.copyfile(ROOT / name, root / name)
            for p in (ROOT / 'patches/dependencies').glob('*.patch'):
                shutil.copyfile(p, root / 'patches/dependencies' / p.name)
            before = cache.namespace(root)
            lock = json.loads((root / 'config/versions.json').read_text())
            lock['upstream']['version'] = '999.0.0'
            (root / 'config/versions.json').write_text(json.dumps(lock))
            manifest = json.loads((root / 'config/vcpkg.json').read_text())
            manifest['version-string'] = '999.0.0'
            (root / 'config/vcpkg.json').write_text(json.dumps(manifest))
            self.assertEqual(before, cache.namespace(root))
            policy = json.loads((root / 'config/cache.json').read_text())
            policy['retentionDays'] = 7
            policy['legacySnapshots'] = []
            policy['compatibleNamespaces'] = ['a' * 24]
            (root / 'config/cache.json').write_text(json.dumps(policy))
            self.assertEqual(before, cache.namespace(root))
            with (root / 'config/arm64-native.cmake').open('a') as f:
                f.write('\nset(VCPKG_CRT_LINKAGE static)\n')
            self.assertNotEqual(before, cache.namespace(root))


if __name__ == '__main__':
    unittest.main()
