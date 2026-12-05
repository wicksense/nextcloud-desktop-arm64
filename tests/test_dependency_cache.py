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
    def test_official_uploader_multiline_file_command_outputs(self):
        content = ('artifact-id<<ghadelimiter_123\r\n15939080000\r\nghadelimiter_123\r\n'
                   'artifact-digest<<ghadelimiter_456\n' + 'a' * 64 + '\nghadelimiter_456\n')
        fields = cache.action_outputs(content)
        self.assertEqual(fields['artifact-id'], '15939080000')
        self.assertEqual(fields['artifact-digest'], 'a' * 64)
        self.assertEqual(cache.action_outputs('artifact-id=17\n')['artifact-id'], '17')
        for bad in ['artifact-id<<end\n17\n', 'artifact-id=1\nartifact-id=2\n']:
            with self.assertRaises(ValueError):
                cache.action_outputs(bad)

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

    def test_inner_package_traversal_and_case_collisions_are_rejected(self):
        abi = 'a' * 64
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            for names in [['../outside.dll'], ['bin/a.dll', 'bin/A.dll'], ['C:/outside.dll']]:
                inner = io.BytesIO()
                with zipfile.ZipFile(inner, 'w') as z:
                    z.writestr('CONTROL', f'Architecture: arm64-native\nAbi: {abi}\n')
                    for name in names:
                        z.writestr(name, b'synthetic')
                artifact = root / 'artifact.zip'
                with zipfile.ZipFile(artifact, 'w') as z:
                    z.writestr(abi + '.zip', inner.getvalue())
                with self.assertRaisesRegex(ValueError, 'Unsafe package'):
                    cache.extract_package(artifact, root / 'cache', abi)

    def test_failed_later_stage_does_not_hide_successful_compilation(self):
        stage = cache.stage_module()
        jobs = [{'name':'base','run_attempt':1,'conclusion':'success',
                 'steps':[{'name':stage.STEPS['base'],'conclusion':'success'}]},
                {'name':'qml','run_attempt':1,'conclusion':'failure','steps':[]}]
        self.assertTrue(stage.successful_stage(jobs, 'base', 1))
        self.assertFalse(stage.successful_stage(jobs, 'qml', 1))
        self.assertFalse(stage.successful_stage(jobs, 'base', 2))
        jobs[0]['steps'][0]['conclusion'] = 'skipped'
        self.assertFalse(stage.successful_stage(jobs, 'base', 1))

    def test_stage_identity_rejects_tags_other_runs_commits_and_namespaces(self):
        stage = cache.stage_module()
        run = {'id':17,'head_sha':'a' * 40,'run_attempt':1}
        statement = {'schema':1, 'identity':{'repository':'owner/repo',
            'workflow':'.github/workflows/build-dependencies.yml','ref':'refs/heads/main',
            'commit':'a' * 40,'run':17,'attempt':1,'stage':'base','namespace':'b' * 24},
            'toolchain':{'compilerFiles':{'cl.exe':'c' * 64}},'inputs':{'namespace':'b' * 24}}
        import hashlib
        statement['inputsSha256'] = hashlib.sha256(json.dumps(statement['inputs'], sort_keys=True).encode()).hexdigest()
        stage.validate_identity(statement, run, 'base', 'owner/repo', 'b' * 24)
        for key, value in [('ref','refs/tags/main'),('commit','e' * 40),('run',18),
                           ('attempt',2),('namespace','f' * 24),('repository','attacker/repo')]:
            bad = copy.deepcopy(statement);bad['identity'][key] = value
            with self.assertRaises(ValueError, msg=key):
                stage.validate_identity(bad, run, 'base', 'owner/repo', 'b' * 24)

    def test_application_version_does_not_invalidate_dependency_namespace(self):
        import shutil
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            for folder in ['config', 'patches/dependencies', 'scripts']:
                (root / folder).mkdir(parents=True, exist_ok=True)
            for name in ['config/versions.json', 'config/vcpkg.json', 'config/cache.json',
                         'config/arm64-native.cmake','config/qt-security.json','scripts/dependencies.ps1',
                         'scripts/common.ps1','scripts/build-dependencies.ps1','scripts/prepare-qt-overlays.py']:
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
            (root / 'config/cache.json').write_text(json.dumps(policy))
            self.assertEqual(before, cache.namespace(root))
            with (root / 'config/arm64-native.cmake').open('a') as f:
                f.write('\nset(VCPKG_CRT_LINKAGE static)\n')
            self.assertNotEqual(before, cache.namespace(root))


if __name__ == '__main__':
    unittest.main()
