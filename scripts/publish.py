#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Promote exact, previously tested candidate bytes after manual release approval."""
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import zipfile

MAX_BUNDLE = 3 * 1024**3
ROOT = pathlib.Path(__file__).resolve().parents[1]
# Approval-only edits may follow a build. Runtime, compiler, packaging and
# verification policy edits require a new validated bundle (which may reuse a
# sealed compiled checkpoint); an ancestor relationship alone is insufficient.
POLICY_INPUTS = ('config/installer.json', 'config/arm64-native.cmake', 'config/qt-security.json',
    'config/vcpkg.json', 'config/dependencies.lock.json',
    'scripts/build-arm64.ps1', 'scripts/common.ps1', 'scripts/dependencies.ps1',
    'scripts/fetch-upstream.ps1', 'scripts/apply-patches.ps1', 'scripts/MsiInspection.cs',
    'scripts/prune-unused-crt.py', 'scripts/test-icon-renderer.ps1', 'scripts/test-qt-configuration.ps1',
    'scripts/prepare-qt-overlays.py', 'scripts/checkpoint.py', 'scripts/dependency-cache.py',
    'scripts/stage-provenance.py', 'scripts/run-build-stage.ps1', 'scripts/deploy-runtime.py',
    'scripts/record-suppliers.ps1', 'scripts/package.ps1', 'scripts/transform-wix.py',
    'scripts/pe_audit.py', 'scripts/compiler_configuration.py', 'scripts/test-compiler-configuration.ps1',
    'tests/fixtures/compiler-baseline-flags.json', 'tests/fixtures/compiler-generated-baseline.json',
    'scripts/deploy-qt-translations.ps1',
    'tools/compiler-probe/CMakeLists.txt', 'tools/compiler-probe/probe.h',
    'tools/compiler-probe/main.cpp', 'tools/compiler-probe/module.cpp', 'tools/compiler-probe/shared.cpp',
    'scripts/verify-build.ps1', 'scripts/build_inventory.py',
    'scripts/make-evidence.py', 'scripts/validate-evidence.ps1', '.github/workflows/build-arm64.yml')
REQUIRED_VERIFICATION = ('architecture', 'imports', 'version', 'cabinet', 'install', 'startupOffscreen', 'uninstall')


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def api(path):
    return json.loads(run('gh', 'api', path))


def digest(path):
    with pathlib.Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def validate_environment(environment):
    reviewers = [r for r in environment['protection_rules'] if r['type'] == 'required_reviewers']
    if not reviewers or not reviewers[0].get('reviewers') or environment.get('can_admins_bypass') is not False:
        raise ValueError('Mandatory manual release reviewers and disabled administrator bypass are required.')
    # The sole maintainer may approve their own dispatch. GitHub still pauses the
    # environment job for explicit approval; it is never satisfied by this script.


def validate_candidate(info, approval, repository, default_branch, comparison):
    if (approval.get('schema') != 2 or approval.get('approved') is not True
            or not approval.get('ownerApproval')
            or type(approval.get('candidateAttempt')) is not int or approval['candidateAttempt'] < 1
            or not re.fullmatch('[a-f0-9]{40}', approval.get('candidateCommit') or '')
            or not re.fullmatch('[a-f0-9]{64}', approval.get('bundleSha256') or '')
            or not re.fullmatch('[a-f0-9]{64}', approval.get('installerSha256') or '')):
        raise ValueError('Explicit approval must identify the candidate commit, attempt, bundle and installer bytes.')
    if (info['id'] != approval['candidateRun'] or info['run_attempt'] != approval['candidateAttempt']
            or info['head_sha'] != approval['candidateCommit'] or info['status'] != 'completed'
            or info['conclusion'] != 'success' or info['event'] != 'workflow_dispatch'
            or info['head_repository']['full_name'] != repository or info.get('pull_requests')
            or info['head_branch'] != default_branch or info['path'] != '.github/workflows/build-arm64.yml'
            or comparison['merge_base_commit']['sha'] != info['head_sha']):
        raise ValueError('Select the exact successful manual candidate from an ancestor of the approval commit on main.')


def verify_bundle(archive, lock, approval):
    names, folded = archive.namelist(), set()
    if sum(p.file_size for p in archive.infolist()) > 12 * 1024**3:
        raise ValueError('Oversized expanded bundle')
    for entry in archive.infolist():
        path = pathlib.PurePosixPath(entry.filename)
        key = entry.filename.casefold()
        kind = (entry.external_attr >> 16) & 0o170000
        if (not entry.filename or entry.is_dir() or path.is_absolute() or '..' in path.parts
                or path.as_posix() != entry.filename or '\\' in entry.filename or ':' in entry.filename
                or key in folded or kind not in (0, 0o100000)):
            raise ValueError('Unsafe artifact paths/types')
        folded.add(key)
    def document(name):
        if archive.getinfo(name).file_size > 16 * 1024**2:
            raise ValueError('Oversized evidence document')
        return json.loads(archive.read(name).decode('utf-8-sig'))
    checked = {}
    for line in archive.read('SHA256SUMS.txt').decode().splitlines():
        checksum, name = line.split('  ', 1)
        if not re.fullmatch('[a-f0-9]{64}', checksum) or name in checked:
            raise ValueError('Malformed checksum list')
        with archive.open(name) as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != checksum:
                raise ValueError('Artifact checksum mismatch: ' + name)
        checked[name] = checksum
    if set(checked) | {'SHA256SUMS.txt'} != set(names):
        raise ValueError('Unhashed artifact content')
    required = {'corresponding-source.tar.gz', 'source-inventory.json', 'source-materials.json',
                'sbom.cdx.json', 'sbom-validation.json', 'runtime-ownership.json', 'provenance.json'}
    if not required <= set(names):
        raise ValueError('Missing source, SBOM or provenance evidence')
    inventory = document('source-inventory.json')
    recorded_inputs = {item['path']: item['sha256'] for item in inventory}
    if len(recorded_inputs) != len(inventory):
        raise ValueError('Duplicate corresponding-source inventory paths')
    for name in POLICY_INPUTS:
        if recorded_inputs.get('orchestration/' + name) != digest(ROOT / name):
            raise ValueError('Candidate build/security policy differs from current approval: ' + name)
    source = document('source-lock.json')
    if any(source[k] != lock['upstream'][k] for k in ('repository', 'tag', 'commit', 'version')):
        raise ValueError('Build does not match the currently approved upstream lock')
    status = document('build-status.json')
    if type(source.get('candidate')) is not bool or status.get('sourceCandidate') is not source['candidate']:
        raise ValueError('Inconsistent historical candidate identity')
    # These flags describe policy WHEN BUILT. Current protected approval, exact
    # hashes and the upstream/security pins authorize promotion, without rebuilding
    # or editing the signed bundle merely to flip historical approval flags.
    recorded = document('toolchain-lock.json')
    for key, value in lock.items():
        if key not in ('upstream', 'policy') and recorded.get(key) != value:
            raise ValueError('Candidate dependency/security pins differ from current approval: ' + key)
    if ({k: v for k, v in recorded['policy'].items() if k != 'releaseApproved'}
            != {k: v for k, v in lock['policy'].items() if k != 'releaseApproved'}):
        raise ValueError('Candidate runtime/security policy differs from current approval')
    if document('patch-manifest.json') != json.loads(pathlib.Path('patches/manifest.json').read_text()):
        raise ValueError('Candidate patches differ from current approval')
    installer = f'Nextcloud-{lock["upstream"]["version"]}-Unofficial-arm64.msi'
    if approval['upstreamCommit'] != source['commit'] or checked.get(installer) != approval['installerSha256']:
        raise ValueError('Approval does not identify these exact installer bytes')
    verification = document('verification.json')
    if any(verification.get(key) != 'passed' for key in REQUIRED_VERIFICATION):
        raise ValueError('Required installer verification incomplete')
    sbom = document('sbom-validation.json')
    if sbom.get('schemaValidation') != 'passed' or sbom.get('runtimeCoverage') != 'passed':
        raise ValueError('SBOM validation/coverage incomplete')
    return source, installer


def verify_invocation(verified, repository, run_id, attempt):
    expected = f'https://github.com/{repository}/actions/runs/{run_id}/attempts/{attempt}'
    if not any(v['verificationResult']['statement'].get('predicate', {}).get('runDetails', {})
               .get('metadata', {}).get('invocationId') == expected for v in verified):
        raise ValueError('Attestation does not identify the approved run attempt')


def main():
    repository = os.environ['GITHUB_REPOSITORY']
    run_id = str(int(os.environ['BUILD_RUN_ID']))
    approval_commit = os.environ['GITHUB_SHA']
    if (os.environ['GITHUB_REF'] != 'refs/heads/main' or os.environ['GITHUB_EVENT_NAME'] != 'workflow_dispatch'
            or os.environ['GITHUB_WORKFLOW_REF'] != repository + '/.github/workflows/publish-approved.yml@refs/heads/main'):
        raise ValueError('Publication requires the protected manual main-branch workflow.')
    lock = json.loads(pathlib.Path('config/versions.json').read_text())
    if lock['policy']['releaseApproved'] is not True:
        raise ValueError('Release approval flag is false. Finish validation and review the lock first.')
    approval = json.loads(pathlib.Path('config/release-approval.json').read_text())
    if str(approval['candidateRun']) != run_id:
        raise ValueError('The dispatched candidate is not the approved run.')
    device = approval['deviceValidationRecord']
    if not device or not re.fullmatch(r'docs/audit/[A-Za-z0-9_.-]+\.json', device):
        raise ValueError('A reviewed physical-device validation record is required.')
    validation = json.loads(pathlib.Path(device).read_text())
    if validation.get('result') != 'passed' or validation.get('installerSha256') != approval['installerSha256']:
        raise ValueError('Device validation does not cover the approved installer.')
    if digest('docs/audit/independent-audit-9a5dad7.md') != approval['independentAuditSha256']:
        raise ValueError('Independent audit identity differs from the approval.')
    validate_environment(api(f'repos/{repository}/environments/release'))
    default_branch = api(f'repos/{repository}')['default_branch']
    if default_branch != 'main' or api(f'repos/{repository}/commits/main')['sha'] != approval_commit:
        raise ValueError('Main advanced while publication awaited review; redispatch and review current policy.')
    info = api(f'repos/{repository}/actions/runs/{run_id}')
    comparison = api(f'repos/{repository}/compare/{info["head_sha"]}...{approval_commit}')
    validate_candidate(info, approval, repository, default_branch, comparison)
    if not api(f'repos/{repository}/commits/{info["head_sha"]}')['commit']['verification']['verified']:
        raise ValueError('Candidate orchestration commit is not verified signed.')
    listing = api(f'repos/{repository}/actions/runs/{run_id}/artifacts?per_page=100')
    artifacts = [a for a in listing['artifacts'] if a['name'] == 'native-arm64-installer']
    if listing['total_count'] != len(listing['artifacts']) or len(artifacts) != 1:
        raise ValueError('No unique candidate bundle artifact')
    artifact = artifacts[0]
    if (artifact['expired'] or artifact['workflow_run']['id'] != int(run_id)
            or not re.fullmatch('sha256:[a-f0-9]{64}', artifact.get('digest') or '')
            or not 0 < artifact['size_in_bytes'] <= MAX_BUNDLE):
        raise ValueError('Invalid, expired or oversized candidate artifact')
    destination = pathlib.Path('.work/publish')
    destination.mkdir(parents=True, exist_ok=False)
    outer = destination / 'artifact.zip'
    with outer.open('wb') as stream:
        subprocess.run(['gh', 'api', f'repos/{repository}/actions/artifacts/{artifact["id"]}/zip'], stdout=stream, check=True)
    if digest(outer) != artifact['digest'][7:]:
        raise ValueError('Candidate artifact digest mismatch')
    bundle = destination / 'verified-build.zip'
    with zipfile.ZipFile(outer) as archive:
        if (archive.namelist() != ['verified-build.zip'] or archive.infolist()[0].file_size > MAX_BUNDLE
                or (archive.infolist()[0].external_attr >> 16) & 0o170000 not in (0, 0o100000)):
            raise ValueError('Unexpected candidate artifact members')
        with archive.open('verified-build.zip') as source, bundle.open('wb') as target:
            shutil.copyfileobj(source, target)
    if digest(bundle) != approval['bundleSha256']:
        raise ValueError('Bundle differs from the exact approved candidate bytes')
    verified = json.loads(run('gh', 'attestation', 'verify', str(bundle), '--repo', repository,
        '--signer-workflow', repository + '/.github/workflows/build-arm64.yml',
        '--source-ref', 'refs/heads/main', '--source-digest', info['head_sha'], '--deny-self-hosted-runners', '--format', 'json'))
    verify_invocation(verified, repository, int(run_id), info['run_attempt'])
    with zipfile.ZipFile(bundle) as archive:
        source, installer = verify_bundle(archive, lock, approval)
        archive.extractall(destination / 'files')
    version = lock['upstream']['version']
    notes = destination / 'release-notes.txt'
    notes.write_text(f'Unofficial native Windows ARM64 build of official Nextcloud Desktop {version}.\n\n'
        f'Upstream commit: {source["commit"]}\nCandidate commit: {info["head_sha"]}\n'
        f'Approval commit: {approval_commit}\nBuild: https://github.com/{repository}/actions/runs/{run_id}\n'
        f'Bundle SHA-256: {approval["bundleSha256"]}\nInstaller SHA-256: {approval["installerSha256"]}\n\n'
        'Unsigned MSI. No root certificate is installed. Built-in updater is disabled; updates require '
        'manual approval. Verify the ZIP attestation and internal SHA256SUMS before installation. '
        'See repository testing documentation and maintainer device-validation records for feature status. '
        'Includes corresponding source, supplier SBOMs and provenance. No bit-for-bit reproducibility claim.\n')
    # Tag the actual candidate source, not the later approval-only commit. Earlier
    # releases remain immutable; promotion never edits/rebuilds the signed bundle.
    if api(f'repos/{repository}/commits/main')['sha'] != approval_commit:
        raise ValueError('Approval policy changed during verification; redispatch and review current main.')
    run('gh', 'release', 'create', f'v{version}-arm64-{run_id}', '--repo', repository, '--target', info['head_sha'],
        '--title', f'Nextcloud {version} — Unofficial ARM64', '--notes-file', str(notes),
        str(bundle), str(destination / 'files' / installer), str(destination / 'files' / 'SHA256SUMS.txt'))


if __name__ == '__main__':
    main()
