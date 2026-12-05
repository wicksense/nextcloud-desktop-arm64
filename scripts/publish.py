#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Promote a verified default-branch build only after the release environment gate."""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import zipfile


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def api(path):
    return json.loads(run('gh', 'api', path))


def main():
    repository = os.environ['GITHUB_REPOSITORY']
    run_id = str(int(os.environ['BUILD_RUN_ID']))
    lock = json.loads(pathlib.Path('config/versions.json').read_text())
    if not lock['policy']['releaseApproved']:
        raise ValueError('Release approval flag is false. Finish validation and review the lock first.')
    approval = json.loads(pathlib.Path('config/release-approval.json').read_text())
    if not approval['approved'] or str(approval['candidateRun']) != run_id or not approval['ownerApproval']:
        raise ValueError('Explicit approval of this exact candidate has not been recorded.')
    device = approval['deviceValidationRecord']
    if not device or not re.fullmatch(r'docs/audit/[A-Za-z0-9_.-]+\.json', device):
        raise ValueError('A reviewed physical-device validation record is required.')
    validation = json.loads(pathlib.Path(device).read_text())
    if validation.get('result') != 'passed' or validation.get('installerSha256') != approval['installerSha256']:
        raise ValueError('Device validation does not cover the approved installer.')
    environment = api(f'repos/{repository}/environments/release')
    reviewers = [r for r in environment['protection_rules'] if r['type'] == 'required_reviewers']
    if not reviewers or not reviewers[0].get('reviewers') or not reviewers[0].get('prevent_self_review'):
        raise ValueError('Configure required reviewers and prevent self-review on the release environment.')
    info = api(f'repos/{repository}/actions/runs/{run_id}')
    default_branch = api(f'repos/{repository}')['default_branch']
    head = api(f'repos/{repository}/commits/{default_branch}')['sha']
    if (info['conclusion'] != 'success' or info['event'] != 'workflow_dispatch'
            or info['head_repository']['full_name'] != repository
            or info['head_branch'] != default_branch or info['head_sha'] != head
            or info['path'] != '.github/workflows/build-arm64.yml'):
        raise ValueError('Select a successful manual build of the current approved default-branch commit.')
    destination = pathlib.Path('.work/publish')
    destination.mkdir(parents=True, exist_ok=False)
    run('gh', 'run', 'download', run_id, '--repo', repository, '--name', 'native-arm64-installer', '--dir', str(destination))
    bundle = destination / 'verified-build.zip'
    run('gh', 'attestation', 'verify', str(bundle), '--repo', repository,
        '--signer-workflow', repository + '/.github/workflows/build-arm64.yml',
        '--source-ref', 'refs/heads/main', '--source-digest', info['head_sha'], '--deny-self-hosted-runners')
    with zipfile.ZipFile(bundle) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names) or any(pathlib.PurePosixPath(n).is_absolute() or '..' in pathlib.PurePosixPath(n).parts or '\\' in n for n in names):
            raise ValueError('Unsafe artifact paths')
        sums = archive.read('SHA256SUMS.txt').decode().splitlines()
        checked = set()
        for line in sums:
            checksum, name = line.split('  ', 1)
            if not re.fullmatch('[a-f0-9]{64}', checksum) or name in checked:
                raise ValueError('Malformed checksum list')
            if hashlib.sha256(archive.read(name)).hexdigest() != checksum:
                raise ValueError('Artifact checksum mismatch: ' + name)
            checked.add(name)
        if checked | {'SHA256SUMS.txt'} != set(names):
            raise ValueError('Unhashed artifact content')
        source = json.loads(archive.read('source-lock.json').decode('utf-8-sig'))
        if source.get('candidate') is not False:
            raise ValueError('An unapproved upstream candidate cannot be published')
        status = json.loads(archive.read('build-status.json'))
        if status['sourceCandidate'] or not status['releaseApproved']:
            raise ValueError('The bundle is not an approved-source publication build')
        installer = f'Nextcloud-{lock["upstream"]["version"]}-Unofficial-arm64.msi'
        if approval['upstreamCommit'] != source['commit'] or hashlib.sha256(archive.read(installer)).hexdigest() != approval['installerSha256']:
            raise ValueError('Approval does not identify these exact installer bytes')
        if any(source[k] != lock['upstream'][k] for k in ('repository', 'tag', 'commit', 'version')):
            raise ValueError('Build does not match the approved upstream lock')
        verification = json.loads(archive.read('verification.json').decode('utf-8-sig'))
        for key in ('architecture', 'imports', 'version', 'cabinet', 'install', 'startupOffscreen', 'uninstall'):
            if verification[key] != 'passed':
                raise ValueError('Required verification incomplete')
        if 'corresponding-source.tar.gz' not in names:
            raise ValueError('Missing corresponding source')
        archive.extractall(destination / 'files')
    version = lock['upstream']['version']
    notes = destination / 'release-notes.txt'
    notes.write_text(f'Unofficial native Windows ARM64 build of official Nextcloud Desktop {version}.\n\n'
        f'Upstream commit: {source["commit"]}\nBuild: https://github.com/{repository}/actions/runs/{run_id}\n\n'
        'Unsigned MSI. No root certificate is installed. Built-in updater is disabled; updates require '
        'manual approval. Verify the ZIP attestation and internal SHA256SUMS before installation. '
        'See repository testing documentation and maintainer device-validation records for feature status. '
        'Includes corresponding source, supplier SBOMs and provenance. No bit-for-bit reproducibility claim.\n')
    # Unique tags retain earlier releases; there is no overwrite/delete path.
    run('gh', 'release', 'create', f'v{version}-arm64-{run_id}', '--repo', repository, '--target', head,
        '--title', f'Nextcloud {version} — Unofficial ARM64', '--notes-file', str(notes),
        str(bundle), str(destination / 'files' / f'Nextcloud-{version}-Unofficial-arm64.msi'),
        str(destination / 'files' / 'SHA256SUMS.txt'))


if __name__ == '__main__':
    main()
