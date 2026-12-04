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
    for path in ['config/arm64-native.cmake', 'scripts/dependencies.ps1']:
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


def producer_boundary(run, jobs, config):
    """Return (accepted, fixed artifact cutoff); legacy exceptions are reviewed data."""
    source_jobs = {'base', 'icons', 'qml', 'full', 'warm', config['boundaryJob']}
    boundary = any(j['name'] == config['boundaryJob'] and j.get('conclusion') == 'success' for j in jobs)
    if boundary and all(j['name'] in source_jobs for j in jobs):
        return True, None
    for snapshot in config.get('legacySnapshots', []):
        if run['id'] == snapshot['run'] and run['head_sha'] == snapshot['commit']:
            # The immutable timestamps/digests bind only artifacts inspected at a
            # known dependency-only point. A later rerun/client cannot extend it.
            return True, snapshot['before']
    return False, None


def before_cutoff(item, cutoff):
    if cutoff is None:
        return True
    if not all(key in item for key in ('created_at', 'updated_at')):
        return False
    def utc(value):
        result = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
        if result.tzinfo is None:
            raise ValueError('Cache cutoff/timestamp must have a UTC offset')
        return result.astimezone(datetime.timezone.utc)
    limit = utc(cutoff)
    return utc(item['created_at']) < limit and utc(item['updated_at']) < limit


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
    config = json.loads((ROOT / 'config/cache.json').read_text())
    repo = api.json('')
    workflow = api.json(f"actions/workflows/{config['producerWorkflow']}")
    if workflow['path'] != '.github/workflows/' + config['producerWorkflow']:
        raise ValueError('Cache workflow identity mismatch')
    namespaces = [namespace()] + config.get('compatibleNamespaces', [])
    if any(not re.fullmatch(r'[a-f0-9]{24}', value) for value in namespaces):
        raise ValueError('Invalid reviewed compatible cache namespace')
    prefixes = [(source, value, ('vcpkgsrc-' if source else 'vcpkg-') + value + '-')
                for value in namespaces for source in (False, True)]
    seen = set()
    evidence = []
    runs = api.pages(f"actions/workflows/{workflow['id']}/runs?branch={repo['default_branch']}&event=workflow_dispatch", 'workflow_runs', 1)
    for run in runs:
        if not trusted_run(run, workflow['id'], repo['id'], repo['default_branch']):
            continue
        if current_run_only and str(run['id']) != os.environ['GITHUB_RUN_ID']:
            continue
        jobs = list(api.pages(f"actions/runs/{run['id']}/jobs?filter=all", 'jobs', 5))
        accepted, cutoff = producer_boundary(run, jobs, config)
        if not accepted:
            print(f"Ignoring run {run['id']}: no reviewed producer-only boundary", flush=True)
            continue
        for item in api.pages(f"actions/runs/{run['id']}/artifacts", 'artifacts', 5):
            if not before_cutoff(item, cutoff):
                continue
            name = item['name']
            match = next(((source, value, prefix) for source, value, prefix in prefixes if name.startswith(prefix)), None)
            if match is None:
                continue
            is_source, producer_namespace, prefix = match
            abi = name.removeprefix(prefix)
            if (not re.fullmatch(ABI, abi)
                    or ('src-' if is_source else '') + abi in seen or item['expired']):
                continue
            digest = item.get('digest', '')
            if not re.fullmatch(r'sha256:[a-f0-9]{64}', digest):
                raise ValueError('Missing GitHub artifact integrity digest')
            if item['size_in_bytes'] > MAX_ARCHIVE:
                raise ValueError('Oversized cache artifact')
            temporary = cache / 'download.partial'
            with api.request(api.base + f"actions/artifacts/{item['id']}/zip") as response, temporary.open('wb') as target:
                total = 0
                while block := response.read(1024 * 1024):
                    total += len(block)
                    if total > MAX_ARCHIVE:
                        raise ValueError('Oversized cache response')
                    target.write(block)
            if sha256(temporary) != digest[7:]:
                raise ValueError('GitHub artifact digest mismatch')
            try:
                package = (extract_source(temporary, logs.parent / 'downloads/vcpkg', abi) if is_source
                           else extract_package(temporary, cache, abi))
            except ValueError as error:
                raise ValueError(f"Cache artifact {item['id']} ({name}) rejected: {error}") from error
            temporary.unlink()
            seen.add(('src-' if is_source else '') + abi)
            evidence.append({'kind': 'source' if is_source else 'binary', 'abi': abi, 'producerNamespace': producer_namespace, 'legacyCutoff': cutoff, 'run': run['id'], 'commit': run['head_sha'],
                             'artifact': item['id'], 'artifactSha256': digest[7:],
                             'packageSha256': sha256(package), 'bytes': package.stat().st_size})
            print(f"Restored package {abi} from trusted dependency run {run['id']}", flush=True)
    report = {'namespace': namespace(), 'elapsedSeconds': time.monotonic() - start,
              'packages': evidence, 'count': sum(x['kind'] == 'binary' for x in evidence),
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
    env.update({'INPUT_NAME': f'{kind}-{namespace()}-{identity}', 'INPUT_PATH': str(package),
                'INPUT_IF-NO-FILES-FOUND': 'error', 'INPUT_RETENTION-DAYS': str(config['retentionDays']),
                'INPUT_COMPRESSION-LEVEL': '0', 'INPUT_OVERWRITE': 'false', 'INPUT_INCLUDE-HIDDEN-FILES': 'false'})
    start = time.monotonic()
    result = subprocess.run([node, str(uploader / 'dist/upload/index.js')], env=env, check=False)
    with (logs / 'cache-uploads.jsonl').open('a') as f:
        f.write(json.dumps({'kind': kind, 'abi': identity, 'bytes': package.stat().st_size,
                            'elapsedSeconds': time.monotonic() - start, 'exitCode': result.returncode}) + '\n')
    if result.returncode:
        raise RuntimeError(f'Package persistence failed for {package.stem}; see official uploader diagnostics')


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
    child = subprocess.Popen(command)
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
    parser.add_argument('--phase', choices=['base', 'icons', 'qml', 'full'], default='full')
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
