# SPDX-License-Identifier: GPL-2.0-or-later
import copy
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('publisher', ROOT / 'scripts/publish.py')
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)
REPOSITORY = 'wicksense/nextcloud-desktop-arm64'
BUILD = 'a' * 40
APPROVAL = 'b' * 40


def zipped(files):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return output.getvalue()


class ReleaseApprovalTests(unittest.TestCase):
    def setUp(self):
        self.info = {'id': 123, 'run_attempt': 1, 'head_sha': BUILD, 'status': 'completed',
                     'conclusion': 'success', 'event': 'workflow_dispatch', 'head_branch': 'main',
                     'head_repository': {'full_name': REPOSITORY}, 'pull_requests': [],
                     'path': '.github/workflows/build-arm64.yml'}
        self.approval = {'schema': 2, 'approved': True, 'candidateRun': 123, 'candidateCommit': BUILD,
                         'candidateAttempt': 1, 'bundleSha256': 'c' * 64, 'installerSha256': 'd' * 64,
                         'ownerApproval': 'explicit synthetic test approval'}
        self.comparison = {'merge_base_commit': {'sha': BUILD}}
        self.environment = {'can_admins_bypass': False, 'protection_rules': [
            {'type': 'required_reviewers', 'prevent_self_review': False,
             'reviewers': [{'type': 'User', 'reviewer': {'login': 'wicksense'}}]}]}

    def test_sole_owner_review_allowed_but_manual_review_and_no_bypass_required(self):
        publisher.validate_environment(self.environment)
        for change in [{'protection_rules': []}, {'can_admins_bypass': True},
                       {'protection_rules': [{'type': 'required_reviewers', 'reviewers': []}]}]:
            with self.assertRaises(ValueError):
                publisher.validate_environment({**self.environment, **change})

    def test_earlier_main_candidate_can_be_approved_after_build(self):
        publisher.validate_candidate(self.info, self.approval, REPOSITORY, 'main', self.comparison)
        self.assertNotEqual(BUILD, APPROVAL)

    def test_wrong_identity_failed_run_or_unapproved_bytes_are_rejected(self):
        changes = [{'event': 'push'}, {'conclusion': 'failure'}, {'status': 'in_progress'},
                   {'id': 124}, {'run_attempt': 2}, {'head_sha': '9' * 40},
                   {'head_branch': 'candidate'}, {'head_repository': {'full_name': 'other/fork'}},
                   {'path': '.github/workflows/check-upstream.yml'}, {'pull_requests': [{'number': 1}]}]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                publisher.validate_candidate({**self.info, **change}, self.approval, REPOSITORY, 'main', self.comparison)
        for change in [{'approved': False}, {'schema': 1}, {'candidateCommit': None},
                       {'candidateAttempt': None}, {'candidateAttempt': True}, {'bundleSha256': None}, {'installerSha256': None},
                       {'ownerApproval': None}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                publisher.validate_candidate(self.info, {**self.approval, **change}, REPOSITORY, 'main', self.comparison)
        with self.assertRaises(ValueError):
            publisher.validate_candidate(self.info, self.approval, REPOSITORY, 'main', {'merge_base_commit': {'sha': '9' * 40}})

    def test_attestation_must_identify_exact_run_attempt(self):
        def proof(run_id, attempt):
            return [{'verificationResult': {'statement': {'predicate': {'runDetails': {'metadata': {
                'invocationId': f'https://github.com/{REPOSITORY}/actions/runs/{run_id}/attempts/{attempt}'}}}}}}]
        publisher.verify_invocation(proof(123, 1), REPOSITORY, 123, 1)
        for wrong in [proof(123, 2), proof(124, 1), []]:
            with self.assertRaises(ValueError):
                publisher.verify_invocation(wrong, REPOSITORY, 123, 1)

    def bundle(self, source_candidate=True, changes=None):
        lock = json.loads((ROOT / 'config/versions.json').read_text())
        lock['policy']['releaseApproved'] = True
        recorded = copy.deepcopy(lock)
        recorded['policy']['releaseApproved'] = False
        recorded['upstream'] = {**recorded['upstream'], 'version': 'older approved source'}
        installer = f'Nextcloud-{lock["upstream"]["version"]}-Unofficial-arm64.msi'
        files = {name: b'synthetic nonexecutable regression fixture' for name in (
            installer, 'corresponding-source.tar.gz', 'source-inventory.json', 'source-materials.json',
            'sbom.cdx.json', 'runtime-ownership.json', 'provenance.json')}
        documents = {'source-lock.json': {**lock['upstream'], 'candidate': source_candidate},
                     'source-inventory.json': [{'path': 'orchestration/' + name,
                         'sha256': publisher.digest(ROOT / name)} for name in publisher.POLICY_INPUTS],
                     'build-status.json': {'sourceCandidate': source_candidate, 'releaseApproved': False},
                     'toolchain-lock.json': recorded,
                     'patch-manifest.json': json.loads((ROOT / 'patches/manifest.json').read_text()),
                     'verification.json': {k: 'passed' for k in publisher.REQUIRED_VERIFICATION},
                     'sbom-validation.json': {'schemaValidation': 'passed', 'runtimeCoverage': 'passed'}}
        for name, value in (changes or {}).items():
            documents[name] = value
        files.update({name: json.dumps(value).encode() for name, value in documents.items()})
        sums = ''.join(hashlib.sha256(data).hexdigest() + '  ' + name + '\n' for name, data in files.items())
        files['SHA256SUMS.txt'] = sums.encode()
        approval = {**self.approval, 'upstreamCommit': lock['upstream']['commit'],
                    'installerSha256': hashlib.sha256(files[installer]).hexdigest()}
        data = zipped(files)
        approval['bundleSha256'] = hashlib.sha256(data).hexdigest()
        return lock, approval, data

    def test_historical_approval_flags_do_not_require_rebuilding_signed_bundle(self):
        for candidate in (True, False):
            lock, approval, data = self.bundle(candidate)
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                source, installer = publisher.verify_bundle(archive, lock, approval)
            self.assertEqual(source['candidate'], candidate)
            self.assertTrue(installer.endswith('-Unofficial-arm64.msi'))

    def test_current_security_source_and_installer_pins_and_tests_remain_mandatory(self):
        lock, approval, data = self.bundle()
        for change in [{'installerSha256': '0' * 64}, {'upstreamCommit': '0' * 40}]:
            with zipfile.ZipFile(io.BytesIO(data)) as archive, self.assertRaises(ValueError):
                publisher.verify_bundle(archive, lock, {**approval, **change})
        altered_lock = copy.deepcopy(lock);altered_lock['qt']['version'] = 'different'
        with zipfile.ZipFile(io.BytesIO(data)) as archive, self.assertRaises(ValueError):
            publisher.verify_bundle(archive, altered_lock, approval)
        altered_lock = copy.deepcopy(lock);altered_lock['upstream']['commit'] = '0' * 40
        with zipfile.ZipFile(io.BytesIO(data)) as archive, self.assertRaises(ValueError):
            publisher.verify_bundle(archive, altered_lock, approval)
        for change in [{'verification.json': {'architecture': 'passed'}},
                       {'sbom-validation.json': {'schemaValidation': 'failed', 'runtimeCoverage': 'passed'}},
                       {'source-inventory.json': []},
                       {'patch-manifest.json': {'patches': []}}]:
            lock, approval, changed = self.bundle(changes=change)
            with zipfile.ZipFile(io.BytesIO(changed)) as archive, self.assertRaises(ValueError):
                publisher.verify_bundle(archive, lock, approval)

    def exercise_main(self, wrong_bundle=False):
        lock, approval, bundle = self.bundle()
        outer = zipped({'verified-build.zip': bundle})
        approval.update({'deviceValidationRecord': 'docs/audit/device.json',
                         'independentAuditSha256': hashlib.sha256(b'audit fixture').hexdigest()})
        if wrong_bundle:
            approval['bundleSha256'] = '0' * 64
        artifact = {'id': 456, 'name': 'native-arm64-installer', 'expired': False,
                    'workflow_run': {'id': 123}, 'digest': 'sha256:' + hashlib.sha256(outer).hexdigest(),
                    'size_in_bytes': len(outer)}
        responses = {'environments/release': self.environment, '': {'default_branch': 'main'},
                     'commits/main': {'sha': APPROVAL}, 'actions/runs/123': self.info,
                     f'compare/{BUILD}...{APPROVAL}': self.comparison,
                     f'commits/{BUILD}': {'commit': {'verification': {'verified': True}}},
                     'actions/runs/123/artifacts?per_page=100': {'total_count': 1, 'artifacts': [artifact]}}
        commands = []
        def fake_run(*args):
            commands.append(args)
            if args[:3] == ('gh', 'attestation', 'verify'):
                self.assertIn('--source-digest', args)
                self.assertEqual(args[args.index('--source-digest') + 1], BUILD)
                self.assertEqual(args[args.index('--source-ref') + 1], 'refs/heads/main')
                return json.dumps([{'verificationResult': {'statement': {'predicate': {'runDetails': {'metadata': {
                    'invocationId': f'https://github.com/{REPOSITORY}/actions/runs/123/attempts/1'}}}}}}])
            self.assertEqual(args[:3], ('gh', 'release', 'create'))
            return ''
        def download(args, stdout, check):
            self.assertEqual(args, ['gh', 'api', f'repos/{REPOSITORY}/actions/artifacts/456/zip'])
            stdout.write(outer)
        environment = {'GITHUB_REPOSITORY': REPOSITORY, 'BUILD_RUN_ID': '123', 'GITHUB_SHA': APPROVAL,
                       'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
                       'GITHUB_WORKFLOW_REF': REPOSITORY + '/.github/workflows/publish-approved.yml@refs/heads/main'}
        with tempfile.TemporaryDirectory() as folder:
            previous = pathlib.Path.cwd()
            try:
                os.chdir(folder)
                for name, data in {'config/versions.json': json.dumps(lock),
                                   'config/release-approval.json': json.dumps(approval),
                                   'docs/audit/device.json': json.dumps({'result': 'passed', 'installerSha256': approval['installerSha256']}),
                                   'docs/audit/independent-audit-9a5dad7.md': 'audit fixture',
                                   'patches/manifest.json': (ROOT / 'patches/manifest.json').read_text()}.items():
                    path = pathlib.Path(name);path.parent.mkdir(parents=True, exist_ok=True);path.write_text(data)
                with mock.patch.dict(os.environ, environment), mock.patch.object(publisher, 'api',
                        side_effect=lambda path: responses[path.removeprefix('repos/' + REPOSITORY).lstrip('/')].copy()), \
                        mock.patch.object(publisher, 'run', side_effect=fake_run), \
                        mock.patch.object(publisher.subprocess, 'run', side_effect=download):
                    if wrong_bundle:
                        with self.assertRaisesRegex(ValueError, 'Bundle differs'):
                            publisher.main()
                    else:
                        publisher.main()
            finally:
                os.chdir(previous)
        return commands

    def test_complete_mocked_promotion_reuses_candidate_and_tags_its_source(self):
        commands = self.exercise_main()
        release = next(c for c in commands if c[:3] == ('gh', 'release', 'create'))
        self.assertEqual(release[release.index('--target') + 1], BUILD)
        self.assertNotIn(APPROVAL, release)

    def test_bundle_tampering_stops_before_attestation_or_publication(self):
        self.assertEqual(self.exercise_main(wrong_bundle=True), [])


if __name__ == '__main__':
    unittest.main()
