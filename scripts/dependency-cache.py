#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Per-ABI vcpkg files cache, persisted immediately as immutable Actions artifacts.

Only the fixed default-branch dependency workflow can produce accepted entries.
Candidate/client/PR jobs may read them, but their artifacts are never accepted.
No external packages or long-lived credentials are used by this helper.
"""
import argparse
import ctypes
import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
ABI = r'(?:[a-f0-9]{40}|[a-f0-9]{64})'
MAX_ARCHIVE = 3 * 1024**3


def sha256(path):
    h = hashlib.sha256()
    with pathlib.Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def namespace(root=ROOT):
    lock = json.loads((root / 'config/versions.json').read_text())
    manifest = json.loads((root / 'config/vcpkg.json').read_text())
    settings = json.loads((root / 'config/cache.json').read_text())
    data = {'vcpkg': lock['vcpkg'], 'qt': lock['qt'],
            'manifest': {k: v for k, v in manifest.items() if k not in ('name', 'version-string')},
            'cache': {k: settings[k] for k in ('schema', 'namespaceVersion', 'provider', 'uploader')}}
    for path in ['config/arm64-native.cmake', 'config/qt-security.json', 'scripts/dependencies.ps1',
                 'scripts/build-dependencies.ps1', 'scripts/common.ps1', 'scripts/prepare-qt-overlays.py']:
        data[path] = sha256(root / path)
    data['patches'] = {p.name: sha256(p) for p in sorted((root / 'patches/dependencies').glob('*.patch'))}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:24]


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != 'https':
            raise ValueError('Refuse non-HTTPS artifact redirect')
        result = super().redirect_request(req, fp, code, msg, headers, newurl)
        if urllib.parse.urlsplit(req.full_url).netloc != urllib.parse.urlsplit(newurl).netloc:
            result.remove_header('Authorization')
        return result


class GitHub:
    def __init__(self):
        self.repo = os.environ['GITHUB_REPOSITORY']
        if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', self.repo):
            raise ValueError('Invalid repository')
        self.base = f'https://api.github.com/repos/{self.repo}/'
        self.token = os.environ.get('GH_TOKEN', '')
        self.opener = urllib.request.build_opener(SafeRedirect())

    def request(self, endpoint):
        if endpoint != self.base.rstrip('/') and not endpoint.startswith(self.base):
            raise ValueError('Refuse token outside this repository API')
        headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'nextcloud-arm64-cache',
                   'X-GitHub-Api-Version': '2022-11-28'}
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'
        return self.opener.open(urllib.request.Request(endpoint, headers=headers), timeout=120)

    def json(self, path):
        with self.request(self.base + path if path else self.base.rstrip('/')) as f:
            return json.load(f)

    def pages(self, path, key, max_pages=10):
        sep = '&' if '?' in path else '?'
        for page in range(1, max_pages + 1):
            batch = self.json(f'{path}{sep}per_page=100&page={page}')[key]
            yield from batch
            if len(batch) < 100:
                return


def trusted_run(run, workflow_id, repo_id, branch):
    return (run.get('workflow_id') == workflow_id and run.get('head_branch') == branch
            and run.get('event') == 'workflow_dispatch'
            and run.get('head_repository', {}).get('id') == repo_id
            and not run.get('pull_requests') and re.fullmatch(r'[a-f0-9]{40}', run.get('head_sha', '')))


def stage_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location('stage_provenance', ROOT / 'scripts/stage-provenance.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def download(api, item, target):
    digest = item.get('digest', '')
    if not re.fullmatch(r'sha256:[a-f0-9]{64}', digest) or item['size_in_bytes'] > MAX_ARCHIVE or item['expired']:
        raise ValueError('Missing digest, expired or oversized artifact')
    with api.request(api.base + f"actions/artifacts/{item['id']}/zip") as response, target.open('wb') as out:
        total = 0
        while block := response.read(1024 * 1024):
            total += len(block)
            if total > MAX_ARCHIVE:
                raise ValueError('Oversized cache response')
            out.write(block)
    if sha256(target) != digest[7:]:
        raise ValueError('GitHub artifact digest mismatch')


def extract_package(artifact_zip, destination, abi):
    """Outer artifact ZIP must contain exactly the named opaque vcpkg archive."""
    if not re.fullmatch(ABI, abi):
        raise ValueError('Invalid package ABI')
    destination = pathlib.Path(destination)
    with zipfile.ZipFile(artifact_zip) as z:
        entries = z.infolist()
        if len(entries) != 1 or entries[0].filename != f'{abi}.zip':
            raise ValueError('Unexpected cache artifact members')
        info = entries[0]
        if info.file_size > MAX_ARCHIVE or info.is_dir() or (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise ValueError('Unsafe cache archive')
        # Match Microsoft's files provider: <root>/<first two ABI chars>/<ABI>.zip.
        destination = destination / abi[:2]
        destination.mkdir(parents=True, exist_ok=True)
        out = destination / f'{abi}.zip'
        temporary = out.with_suffix('.partial')
        with z.open(info) as source, temporary.open('wb') as target:
            shutil.copyfileobj(source, target, 1024 * 1024)
        # Catch incomplete archives before allowing vcpkg to consume them.
        with zipfile.ZipFile(temporary) as package:
            names, expanded = set(), 0
            if len(package.infolist()) > 200000:
                raise ValueError('Excessive package entry count')
            for entry in package.infolist():
                name = pathlib.PurePosixPath(entry.filename)
                key = entry.filename.rstrip('/').casefold()
                kind = (entry.external_attr >> 16) & 0o170000
                if (name.is_absolute() or '..' in name.parts or '\\' in entry.filename or ':' in entry.filename
                        or key in names or kind not in (0, 0o100000, 0o040000)):
                    raise ValueError('Unsafe package member path/type')
                names.add(key)
                expanded += entry.file_size
                if expanded > 12 * 1024**3:
                    raise ValueError('Excessive expanded package size')
            if 'CONTROL' not in package.namelist() or package.getinfo('CONTROL').file_size > 1024 * 1024:
                raise ValueError('Missing or oversized vcpkg package identity')
            fields = dict(line.split(': ', 1) for line in package.read('CONTROL').decode().splitlines()
                          if ': ' in line and not line.startswith(' '))
            if fields.get('Abi') != abi or fields.get('Architecture') != 'arm64-native':
                raise ValueError('vcpkg package ABI or architecture mismatch')
        temporary.replace(out)
        return out


def extract_source(artifact_zip, destination, expected_sha):
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(artifact_zip) as z:
        entries = z.infolist()
        if len(entries) != 1 or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.+~-]{0,200}', entries[0].filename):
            raise ValueError('Unexpected source artifact members')
        entry = entries[0]
        if entry.file_size > MAX_ARCHIVE or entry.is_dir():
            raise ValueError('Unsafe source artifact')
        out = destination / entry.filename
        temporary = out.with_name(out.name + '.partial')
        with z.open(entry) as source, temporary.open('wb') as target:
            shutil.copyfileobj(source, target, 1024 * 1024)
        if sha256(temporary) != expected_sha:
            raise ValueError('Source archive digest mismatch')
        temporary.replace(out)
        return out


def restore(cache, logs, current_run_only=False):
    cache.mkdir(parents=True, exist_ok=True)
    logs.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    api = GitHub()
    repo = api.json('')
    selected = [] if current_run_only else json.loads((ROOT / 'config/dependencies.lock.json').read_text())['producers']
    if os.environ.get('CACHE_PRODUCER_RUN'):
        selected = [{'run': int(os.environ['CACHE_PRODUCER_RUN']), 'commit': os.environ['CACHE_PRODUCER_COMMIT'], 'namespace': os.environ['CACHE_PRODUCER_NAMESPACE']}]
    # A producer may consume its own earlier, separately sealed stages even while
    # a later stage is running. Ordinary consumers must use the explicit lock.
    if os.environ.get('GITHUB_WORKFLOW_REF', '').split('@')[0].endswith('/.github/workflows/build-dependencies.yml'):
        selected = [{'run': int(os.environ['GITHUB_RUN_ID']), 'commit': os.environ['GITHUB_SHA'], 'namespace': namespace()}] + selected
    if not selected and os.environ.get('GITHUB_EVENT_NAME') != 'workflow_dispatch':
        raise ValueError('No dependency producer selected; populate dependencies.lock.json')
    seen, evidence, stages = set(), [], []
    verifier = stage_module()
    for chosen in selected:
        workflow_name = chosen.get('workflow', 'build-dependencies.yml')
        if workflow_name not in ('build-dependencies.yml', 'verify-dependency-packages.yml'):
            raise ValueError('Unsupported dependency producer/verification workflow')
        workflow = api.json('actions/workflows/' + workflow_name)
        run = api.json(f"actions/runs/{int(chosen['run'])}")
        if not trusted_run(run, workflow['id'], repo['id'], repo['default_branch']) or run['head_sha'] != chosen['commit']:
            raise ValueError('Selected dependency producer identity changed')
        comparison = api.json(f"compare/{run['head_sha']}...{repo['default_branch']}")
        if comparison['merge_base_commit']['sha'] != run['head_sha']:
            raise ValueError('Dependency producer commit is not on the default branch')
        jobs = list(api.pages(f"actions/runs/{run['id']}/jobs?filter=all", 'jobs'))
        artifacts = list(api.pages(f"actions/runs/{run['id']}/artifacts", 'artifacts'))
        by_id = {a['id']: a for a in artifacts}
        for phase in ('full', 'qml', 'icons', 'base', 'foundation'):
            seal_name = f'sealed-dependencies-{phase}'
            seals = [a for a in artifacts if a['name'] == seal_name and not a['expired']]
            if not seals:
                continue
            if len(seals) != 1 or not verifier.successful_stage(jobs, phase, run['run_attempt']):
                raise ValueError('Dependency stage has no unique successful compilation job')
            temporary = cache / 'seal.zip'
            download(api, seals[0], temporary)
            statement_path = logs / f"dependency-{run['id']}-{phase}.json"
            with zipfile.ZipFile(temporary) as z:
                if set(z.namelist()) != {'dependency-stage.json', 'provenance.sigstore.json'} or len(z.infolist()) != 2 or any(x.file_size > 8 * 1024**2 for x in z.infolist()):
                    raise ValueError('Invalid dependency seal members')
                statement_path.write_bytes(z.read('dependency-stage.json'))
                bundle = statement_path.with_suffix('.sigstore.json')
                bundle.write_bytes(z.read('provenance.sigstore.json'))
            statement = verifier.read(statement_path)
            verifier.validate_identity(statement, run, phase, api.repo, chosen['namespace'], workflow_name)
            proof = verifier.verify_attestation(statement_path, api.repo, run['head_sha'], run['id'], bundle, workflow_name)
            verifier.write(statement_path.with_suffix('.verification.json'), proof)
            stages.append({'run': run['id'], 'commit': run['head_sha'], 'stage': phase,
                           'statementSha256': sha256(statement_path), 'artifact': seals[0]['id'],
                           'artifactSha256': seals[0]['digest'][7:], 'toolchain': statement['toolchain']})
            # Outputs are bound by the attested manifest to each immutable upload.
            for item in statement['outputs']:
                identity = ('src-' if item['kind'] == 'source' else '') + item['abi']
                if identity in seen:
                    continue
                artifact = by_id.get(item['artifact']) or api.json(f"actions/artifacts/{item['artifact']}")
                if artifact['workflow_run']['id'] != item.get('origin', {}).get('run', run['id']):
                    raise ValueError('Package origin run does not match signed verification')
                if artifact['name'] != item['name'] or artifact['digest'] != 'sha256:' + item['artifactSha256']:
                    raise ValueError('Package does not match its signed stage statement')
                temporary = cache / 'download.partial'
                download(api, artifact, temporary)
                package = (extract_source(temporary, logs.parent / 'downloads/vcpkg', item['abi']) if item['kind'] == 'source'
                           else extract_package(temporary, cache, item['abi']))
                temporary.unlink()
                if sha256(package) != item['packageSha256']:
                    raise ValueError('Package bytes do not match the signed statement')
                seen.add(identity)
                evidence.append({**item, 'run': run['id'], 'commit': run['head_sha'], 'stage': phase,
                                 'statementSha256': sha256(statement_path), 'bytes': package.stat().st_size})
                print(f"Restored attested {item['kind']} {item['abi']} from run {run['id']}/{phase}", flush=True)
    report = {'schema': 2, 'namespace': namespace(), 'elapsedSeconds': time.monotonic() - start,
              'stages': stages, 'packages': evidence, 'count': sum(x['kind'] == 'binary' for x in evidence),
              'sourceCount': sum(x['kind'] == 'source' for x in evidence)}
    (logs / 'cache-restore.json').write_text(json.dumps(report, indent=2) + '\n')
    return seen


def memory_sample():
    if sys.platform != 'win32':
        return {}
    class Memory(ctypes.Structure):
        _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong) for name in ('total', 'available', 'pageTotal', 'pageAvailable', 'virtualTotal', 'virtualAvailable', 'extended')]
    m = Memory()
    m.length = ctypes.sizeof(m)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        raise ctypes.WinError()
    idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
    if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
        raise ctypes.WinError()
    return {'memoryTotal': m.total, 'memoryAvailable': m.available, 'memoryLoadPercent': m.load,
            'cpuIdle': idle.value, 'cpuTotal': kernel.value + user.value}


def publish_package(package, node, uploader, logs, source=False):
    env = os.environ.copy()
    config = json.loads((ROOT / 'config/cache.json').read_text())
    identity = sha256(package) if source else package.stem
    kind = 'vcpkgsrc' if source else 'vcpkg'
    output_file = logs / 'uploader-output.txt'
    output_file.write_text('')
    env['GITHUB_OUTPUT'] = str(output_file)
    artifact_name = f'{kind}-{namespace()}-{identity}'
    env.update({'INPUT_NAME': artifact_name, 'INPUT_PATH': str(package),
                'INPUT_IF-NO-FILES-FOUND': 'error', 'INPUT_RETENTION-DAYS': str(config['retentionDays']),
                'INPUT_COMPRESSION-LEVEL': '0', 'INPUT_OVERWRITE': 'false', 'INPUT_INCLUDE-HIDDEN-FILES': 'false'})
    start = time.monotonic()
    result = subprocess.run([node, str(uploader / 'dist/upload/index.js')], env=env, check=False)
    with (logs / 'cache-uploads.jsonl').open('a') as f:
        f.write(json.dumps({'kind': kind, 'abi': identity, 'bytes': package.stat().st_size,
                            'elapsedSeconds': time.monotonic() - start, 'exitCode': result.returncode}) + '\n')
    if result.returncode:
        raise RuntimeError(f'Package persistence failed for {package.stem}; see official uploader diagnostics')
    # The official action writes artifact-id and artifact-digest to GITHUB_OUTPUT.
    fields = action_outputs(output_file.read_text())
    record = {'kind': 'source' if source else 'binary', 'abi': identity, 'name': artifact_name,
              'artifact': int(fields['artifact-id']), 'artifactSha256': fields['artifact-digest'],
              'packageSha256': sha256(package)}
    with (logs / 'package-outputs.jsonl').open('a') as f:
        f.write(json.dumps(record) + '\n')


def action_outputs(text):
    """Parse the runner file-command format used by @actions/core.setOutput."""
    result, lines, index = {}, text.splitlines(), 0
    while index < len(lines):
        line = lines[index]
        index += 1
        if not line:
            continue
        if '<<' in line and ('=' not in line or line.index('<<') < line.index('=')):
            name, delimiter = line.split('<<', 1)
            if not name or not delimiter:
                raise ValueError('Invalid action output delimiter')
            values = []
            while index < len(lines) and lines[index] != delimiter:
                values.append(lines[index])
                index += 1
            if index == len(lines):
                raise ValueError('Unterminated action output')
            index += 1
            value = '\n'.join(values)
        else:
            name, value = line.split('=', 1)
        if name in result:
            raise ValueError('Duplicate action output')
        result[name] = value
    return result


def produce(args):
    if os.environ.get('GITHUB_EVENT_NAME') != 'workflow_dispatch' or os.environ.get('GITHUB_REF') != 'refs/heads/' + os.environ['CACHE_DEFAULT_BRANCH']:
        raise ValueError('Only a manually dispatched default-branch dependency workflow can write this cache')
    work, cache = pathlib.Path(args.work), pathlib.Path(args.cache)
    logs = work / 'logs'
    logs.mkdir(parents=True, exist_ok=True)
    restored = restore(cache, logs, args.current_run_only)
    config = json.loads((ROOT / 'config/cache.json').read_text())
    uploader = work / 'artifact-uploader'
    subprocess.run(['git', 'init', str(uploader)], check=True)
    subprocess.run(['git', '-C', str(uploader), 'remote', 'add', 'origin', config['uploader']['repository']], check=True)
    subprocess.run(['git', '-C', str(uploader), 'fetch', '--depth=1', 'origin', config['uploader']['commit']], check=True)
    subprocess.run(['git', '-C', str(uploader), '-c', 'core.hooksPath=NUL', 'checkout', '--detach', config['uploader']['commit']], check=True)
    command = ['pwsh', '-NoProfile', '-File', str(ROOT / 'scripts/build-dependencies.ps1'),
               '-WorkDir', str(work), '-CacheDir', str(cache), '-Phase', args.phase]
    if args.verify_only:
        command.append('-RequireCache')
    # The compiler process tree receives no artifact, API, OIDC or Git credentials.
    # Same-user runner isolation is not a defence against a compromised runner;
    # source review, deterministic selection and separate-runner sealing remain required.
    build_env = {k: v for k, v in os.environ.items() if not any(word in k.upper()
                 for word in ('TOKEN', 'SECRET', 'PASSWORD', 'CREDENTIAL', 'ACTIONS_RUNTIME', 'ACTIONS_ID_TOKEN'))}
    child = subprocess.Popen(command, env=build_env)
    persisted = set(restored)
    stable = {}
    source_hashes = {}
    previous = None
    started = time.monotonic()
    last_sample = 0
    try:
        while True:
            finished = child.poll() is not None
            if time.monotonic() - last_sample >= 15:
                sample = memory_sample()
                sample['elapsedSeconds'] = time.monotonic() - started
                if previous and sample.get('cpuTotal', 0) > previous['cpuTotal']:
                    sample['cpuBusyPercent'] = 100 * (1 - (sample['cpuIdle'] - previous['cpuIdle']) / (sample['cpuTotal'] - previous['cpuTotal']))
                with (logs / 'resources.jsonl').open('a') as f:
                    f.write(json.dumps(sample) + '\n')
                print('Resource sample: ' + json.dumps(sample), flush=True)
                previous = sample if sample.get('cpuTotal') else None
                last_sample = time.monotonic()
            for p in sorted(cache.glob('*/*.zip')):
                if p.stem in persisted or not re.fullmatch(ABI, p.stem):
                    continue
                stat = p.stat()
                identity = (stat.st_size, stat.st_mtime_ns)
                ready = stable.get(p.name) == identity or finished
                stable[p.name] = identity
                if not ready:
                    continue
                try:
                    with zipfile.ZipFile(p) as z:
                        if not z.namelist():
                            continue
                except (OSError, zipfile.BadZipFile):
                    if finished:
                        raise
                    continue
                if not args.verify_only:
                    # Save corresponding source inputs once before publishing a
                    # binary. They remain available even when later ports time out.
                    for source in sorted((work / 'downloads/vcpkg').glob('*')):
                        if not source.is_file() or not source.name.endswith(('.tar.gz', '.tar.xz', '.tar.bz2', '.tgz', '.zip', '.7z', '.tar', '.patch', '.tar.zst')):
                            continue
                        stamp = (source.name, source.stat().st_size, source.stat().st_mtime_ns)
                        if stamp not in source_hashes:
                            source_hashes[stamp] = sha256(source)
                        identity = 'src-' + source_hashes[stamp]
                        if identity not in persisted:
                            publish_package(source, args.node, uploader, logs, source=True)
                            persisted.add(identity)
                    publish_package(p, args.node, uploader, logs)
                persisted.add(p.stem)
            if finished:
                if child.returncode == 0:
                    toolchain = json.loads((logs / 'toolchain-identity.json').read_text(encoding='utf-8-sig'))
                    inputs = {'vcpkg': json.loads((ROOT / 'config/versions.json').read_text())['vcpkg'],
                              'namespace': namespace(), 'manifestSha256': sha256(ROOT / 'config/vcpkg.json'),
                              'securityPatchesSha256': sha256(ROOT / 'patches/manifest.json')}
                    outputs_path = logs / 'package-outputs.jsonl'
                    outputs = [json.loads(x) for x in outputs_path.read_text().splitlines()] if outputs_path.exists() else []
                    statement = {'schema': 1, 'identity': {'repository': os.environ['GITHUB_REPOSITORY'],
                        'workflow': '.github/workflows/build-dependencies.yml', 'ref': os.environ['GITHUB_REF'],
                        'commit': os.environ['GITHUB_SHA'], 'run': int(os.environ['GITHUB_RUN_ID']),
                        'attempt': int(os.environ['GITHUB_RUN_ATTEMPT']), 'stage': os.environ.get('CACHE_STAGE', args.phase),
                        'namespace': namespace()}, 'inputs': inputs,
                        'inputsSha256': hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest(),
                        'toolchain': toolchain, 'outputs': outputs,
                        'materials': json.loads((logs / 'cache-restore.json').read_text())}
                    (logs / 'dependency-stage.json').write_text(json.dumps(statement, indent=2, sort_keys=True) + '\n')
                return child.returncode
            time.sleep(3)
    finally:
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=30)
        samples = [json.loads(line) for line in (logs / 'resources.jsonl').read_text().splitlines()] if (logs / 'resources.jsonl').exists() else []
        busy = [x['cpuBusyPercent'] for x in samples if 'cpuBusyPercent' in x]
        available = [x['memoryAvailable'] for x in samples if 'memoryAvailable' in x]
        timing = json.loads((logs / 'dependency-timing.json').read_text(encoding='utf-8-sig')) if (logs / 'dependency-timing.json').exists() else {}
        report = {'phase': args.phase, 'verifyOnly': args.verify_only, 'currentRunOnly': args.current_run_only,
                  'wallSeconds': time.monotonic() - started, 'vcpkg': timing,
                  'restoredBinaries': len([x for x in restored if not x.startswith('src-')]),
                  'persistedBinaries': len([x for x in persisted - restored if not x.startswith('src-')]),
                  'meanCpuBusyPercent': sum(busy) / len(busy) if busy else None,
                  'minimumAvailableMemoryBytes': min(available) if available else None}
        (logs / 'benchmark.json').write_text(json.dumps(report, indent=2) + '\n')
        if os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as f:
                f.write(f"### Dependencies: {args.phase}\n\n```json\n{json.dumps(report, indent=2)}\n```\n")
        # On ordinary failures this runs after all finished archives were uploaded.
        # Hard runner termination can lose only an upload/package still in flight.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['restore', 'produce'])
    parser.add_argument('--work', required=True)
    parser.add_argument('--cache', required=True)
    parser.add_argument('--phase', choices=['base', 'icons', 'qml', 'remainder', 'full'], default='full')
    parser.add_argument('--node', default='node')
    parser.add_argument('--current-run-only', action='store_true')
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.mode == 'produce':
        return produce(args)
    restore(pathlib.Path(args.cache), pathlib.Path(args.work) / 'logs', args.current_run_only)
    return 0


if __name__ == '__main__':
    sys.exit(main())
