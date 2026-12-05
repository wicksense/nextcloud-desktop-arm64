#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Create, independently seal and verify immutable compiled application state."""
import argparse
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import tarfile
import shutil
import sys
import time
import traceback

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('cache', ROOT / 'scripts/dependency-cache.py')
cache = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cache)
proof = cache.stage_module()


def validate_members(members):
    """Resolve link chains before extraction, including traversal through links."""
    entries, links = {}, {}
    def parts(name):
        path = pathlib.PurePosixPath(name)
        if path.is_absolute() or '\\' in name or ':' in name:
            raise ValueError('Unsafe checkpoint path')
        return list(path.parts)
    def normalize(names):
        result = []
        for part in names:
            if part == '..':
                if not result:
                    raise ValueError('Checkpoint path escapes its root')
                result.pop()
            elif part != '.':
                result.append(part)
        return tuple(result)
    for item in members:
        name = tuple(parts(item.name))
        if '..' in name or name in entries:
            raise ValueError('Duplicate or traversing checkpoint member')
        if not any((item.isfile(), item.isdir(), item.issym(), item.islnk())):
            raise ValueError('Unsupported checkpoint member type')
        entries[name] = item
        if item.issym() or item.islnk():
            links[name] = (list(name[:-1]) if item.issym() else []) + parts(item.linkname)
    def resolve(names, seen=()):
        result = []
        for part in names:
            if part == '..':
                if not result:
                    raise ValueError('Checkpoint link chain escapes its root')
                result.pop()
            elif part != '.':
                result.append(part)
                key = tuple(result)
                if key in links:
                    if key in seen:
                        raise ValueError('Cyclic checkpoint link')
                    result = list(resolve(links[key], seen + (key,)))
        return normalize(result)
    destinations = {}
    for name, item in entries.items():
        destination = resolve(name)
        if not item.issym() and not item.islnk():
            folded = '/'.join(destination).casefold()
            if folded in destinations:
                raise ValueError('Checkpoint destination collision')
            destinations[folded] = name


def write(path, value):
    pathlib.Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def checkpoint_filter(info):
    parts = pathlib.PurePosixPath(info.name).parts
    if (parts[:2] in (('vcpkg', 'buildtrees'), ('vcpkg', 'packages'))
            or parts == ('logs', 'checkpoint-archive.json')):
        return None
    return info


def archive_workspace(work, archive):
    """Create the existing PAX/gzip snapshot without Windows' crashing bsdtar."""
    work, archive = pathlib.Path(work).resolve(), pathlib.Path(archive).resolve()
    if archive.is_relative_to(work):
        raise ValueError('Checkpoint output must be outside the archived workspace')
    archive.parent.mkdir(parents=True, exist_ok=True)
    logs = work / 'logs'
    logs.mkdir(exist_ok=True)
    report = {'backend': 'Python tarfile/PAX + gzip', 'python': sys.version,
              'work': str(work), 'archive': str(archive),
              'freeBytesBefore': shutil.disk_usage(archive.parent).free,
              'excluded': ['vcpkg/buildtrees', 'vcpkg/packages', 'logs/checkpoint-archive.json']}
    started = time.monotonic()
    states = {}
    def state(path):
        value = path.lstat()
        return value.st_size, value.st_mtime_ns, value.st_ino, value.st_mode
    def select(info):
        if (work / info.name).is_junction():
            raise ValueError('Unexpected NTFS junction in checkpoint: ' + info.name)
        selected = checkpoint_filter(info)
        if selected is not None:
            states[info.name] = state(work / info.name)
        return selected
    try:
        with tarfile.open(archive, 'w:gz', format=tarfile.PAX_FORMAT, compresslevel=6) as output:
            output.add(work, arcname='.', filter=select)
        for name, expected in states.items():
            if state(work / name) != expected:
                raise ValueError('Checkpoint input changed while archiving: ' + name)
        with tarfile.open(archive, 'r:gz') as snapshot:
            members = snapshot.getmembers()
            validate_members(members)
            report['members'] = len(members)
            report['regularFileBytes'] = sum(m.size for m in members if m.isfile())
            report['longestMemberPath'] = max((len(m.name) for m in members), default=0)
        report['sha256'] = cache.sha256(archive)
        report['result'] = 'passed'
        return report['sha256']
    except Exception:
        report['result'] = 'failed'
        report['error'] = traceback.format_exc()
        raise
    finally:
        report['elapsedSeconds'] = time.monotonic() - started
        report['archiveBytes'] = archive.stat().st_size if archive.exists() else 0
        report['freeBytesAfter'] = shutil.disk_usage(archive.parent).free
        # Producer-only diagnostics cannot describe their own containing archive.
        write(logs / 'checkpoint-archive.json', report)
        print(json.dumps(report, indent=2), flush=True)


def extract_checked_archive(archive, work, expected_sha256):
    """Archive backend only; production restore verifies signed identity first."""
    if cache.sha256(archive) != expected_sha256:
        raise ValueError('Compiled checkpoint does not match the signed digest')
    with tarfile.open(archive, 'r:gz') as snapshot:
        members = snapshot.getmembers()
        validate_members(members)
        work = pathlib.Path(work)
        work.mkdir(parents=True, exist_ok=True)
        snapshot.extractall(work, members=members, filter='data')


def create(work, output):
    work = pathlib.Path(work)
    creation = proof.read(work / 'logs/checkpoint-archive.json')
    if creation['result'] != 'passed' or creation['sha256'] != os.environ['CHECKPOINT_SHA256'].lower():
        raise ValueError('Checkpoint creation diagnostics do not match the uploaded archive')
    write(output, {'schema': 1, 'identity': {'repository': os.environ['GITHUB_REPOSITORY'],
        'workflow': '.github/workflows/build-arm64.yml', 'ref': os.environ['GITHUB_REF'],
        'commit': os.environ['GITHUB_SHA'], 'run': int(os.environ['GITHUB_RUN_ID']),
        'attempt': int(os.environ['GITHUB_RUN_ATTEMPT'])},
        'compilation': proof.read(work / 'logs/compiled-checkpoint.json'),
        'source': proof.read(work / 'source-lock.json'),
        'toolchain': proof.read(work / 'logs/toolchain-identity.json'),
        'archive': {'name': 'arm64-compiled-checkpoint',
                    'sha256': os.environ['CHECKPOINT_SHA256'].lower(),
                    'artifact': int(os.environ['CHECKPOINT_ARTIFACT_ID']),
                    'artifactSha256': os.environ['CHECKPOINT_ARTIFACT_DIGEST'],
                    'creation': creation}})


def verify_run(statement, api):
    identity = statement['identity']
    run = api.json(f"actions/runs/{identity['run']}")
    if (statement['schema'] != 1 or identity['repository'] != api.repo
            or identity['workflow'] != '.github/workflows/build-arm64.yml'
            or identity['ref'] != 'refs/heads/main' or identity['commit'] != run['head_sha']
            or run['head_repository']['full_name'] != api.repo or run['head_branch'] != 'main'
            or run['path'] not in (identity['workflow'], '.github/workflows/check-upstream.yml') or run.get('pull_requests')):
        raise ValueError('Compiled checkpoint workflow/ref/commit identity mismatch')
    comparison = api.json(f"compare/{run['head_sha']}...main")
    if comparison['merge_base_commit']['sha'] != run['head_sha']:
        raise ValueError('Compiled checkpoint source is not on the protected default branch')
    jobs = list(api.pages(f"actions/runs/{identity['run']}/jobs?filter=all", 'jobs'))
    builds = [j for j in jobs if j['name'] in ('build', 'candidate-build / build') and j['run_attempt'] == identity['attempt']]
    if (len(builds) != 1 or builds[0]['conclusion'] != 'success'
            or not any(s['name'] == 'Compile native application' and s['conclusion'] == 'success' for s in builds[0]['steps'])):
        raise ValueError('The individual application compilation stage was not successful')
    artifact = api.json(f"actions/artifacts/{statement['archive']['artifact']}")
    if (artifact['workflow_run']['id'] != identity['run'] or artifact['name'] != 'arm64-compiled-checkpoint'
            or artifact['digest'] != 'sha256:' + statement['archive']['artifactSha256']):
        raise ValueError('Compiled checkpoint artifact identity/digest mismatch')
    return run


def seal(statement_path):
    statement = proof.read(statement_path)
    run = verify_run(statement, cache.GitHub())
    if (run['id'] != int(os.environ['GITHUB_RUN_ID']) or run['head_sha'] != os.environ['GITHUB_SHA']
            or os.environ['GITHUB_REF'] != 'refs/heads/main'):
        raise ValueError('Checkpoint sealer must use this run and reviewed source commit')
    approved = proof.read(ROOT / 'config/versions.json')['upstream']
    requested = os.getenv('REQUESTED_TAG', '')
    if not requested:
        expected = approved
    else:
        if not re.fullmatch(r'v\d+\.\d+\.\d+', requested):
            raise ValueError('Invalid candidate tag')
        refs = subprocess.check_output(['git', 'ls-remote', approved['repository'],
                                       'refs/tags/' + requested, 'refs/tags/' + requested + '^{}'], text=True).splitlines()
        if not refs:
            raise ValueError('Official candidate tag was not found')
        commit = next((x.split()[0] for x in refs if x.endswith('^{}')), refs[0].split()[0])
        if os.getenv('EXPECTED_COMMIT') and commit != os.environ['EXPECTED_COMMIT']:
            raise ValueError('Official candidate tag changed')
        expected = {**approved, 'tag': requested, 'version': requested[1:], 'commit': commit}
    if any(statement['source'][k] != expected[k] for k in ('repository', 'tag', 'version', 'commit')):
        raise ValueError('Compiled source differs from independently resolved source')
    if statement['source']['candidate'] != bool(requested) or statement['compilation']['upstreamCommit'] != expected['commit']:
        raise ValueError('Candidate/compilation identity was changed')
    command = ". './scripts/common.ps1'; Get-CompilationInputHash -SourceCommit $env:RESOLVED_UPSTREAM"
    environment = {**os.environ, 'RESOLVED_UPSTREAM': expected['commit']}
    inputs = subprocess.check_output(['pwsh', '-NoProfile', '-Command', command], env=environment, text=True).strip()
    if statement['compilation']['compilationInputsHash'] != inputs:
        raise ValueError('Compiled checkpoint inputs differ from reviewed source/configuration')


def restore(statement_path, bundle, archive, work):
    statement = proof.read(statement_path)
    identity = statement['identity']
    verify_run(statement, cache.GitHub())
    verified = proof.verify_attestation(statement_path, identity['repository'], identity['commit'],
        identity['run'], bundle, 'build-arm64.yml')
    work = pathlib.Path(work)
    # Validate the signed digest and every path/link before any extraction; the
    # additional stdlib data filter does not permit new member types or paths.
    extract_checked_archive(archive, work, statement['archive']['sha256'])
    evidence = work / 'logs/checkpoint-proof'
    evidence.mkdir(exist_ok=True)
    shutil.copyfile(statement_path, evidence / 'checkpoint-statement.json')
    shutil.copyfile(bundle, evidence / 'provenance.sigstore.json')
    write(evidence / 'verification.json', verified)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['archive', 'create', 'seal', 'restore'])
    parser.add_argument('--statement')
    parser.add_argument('--work')
    parser.add_argument('--archive')
    parser.add_argument('--bundle')
    args = parser.parse_args()
    if args.mode == 'archive':
        checksum = archive_workspace(args.work, args.archive)
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
                output.write('sha256=' + checksum + '\n')
    elif not args.statement:
        parser.error('--statement is required for signed checkpoint operations')
    elif args.mode == 'create':
        create(args.work, args.statement)
    elif args.mode == 'seal':
        seal(args.statement)
    else:
        restore(args.statement, args.bundle, args.archive, args.work)
