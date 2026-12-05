#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Verify completed foundation packages from an individually evidenced producer.

This attests verification, never retroactively claims a failed Qt stage passed.
No run IDs, timestamp exceptions or compatibility allowlists are embedded here.
"""
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('cache', ROOT / 'scripts/dependency-cache.py')
cache = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cache)


def compilation_receipt(transcript, core, features):
    pattern = (r'(?m)^(?:[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?Z )?'
               r'Completed submission of ([a-z0-9-]+)(?:\[([a-z0-9,-]+)\])?'
               r':arm64-native@([^\s]+) to [1-9][0-9]* binary cache\(s\) in ')
    version = core['Version']
    if core.get('Port-Version', '0') != '0':
        version += '#' + core['Port-Version']
    expected_features = set(features) | {'core'}
    for name, selected, actual_version in re.findall(pattern, transcript):
        if (name == core['Package'] and actual_version == version
                and (set(selected.split(',')) if selected else {'core'}) == expected_features):
            return True
    return False


def main(work, cache_dir, origin_run):
    work, cache_dir = pathlib.Path(work), pathlib.Path(cache_dir)
    logs = work / 'logs'
    logs.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    api = cache.GitHub()
    run = api.json(f'actions/runs/{int(origin_run)}')
    workflow = api.json('actions/workflows/build-dependencies.yml')
    repo = api.json('')
    if not cache.trusted_run(run, workflow['id'], repo['id'], 'main') or run['status'] != 'completed':
        raise ValueError('Select a completed manual default-branch dependency producer')
    comparison = api.json(f"compare/{run['head_sha']}...main")
    commit = api.json('commits/' + run['head_sha'])
    if comparison['merge_base_commit']['sha'] != run['head_sha'] or not commit['commit']['verification']['verified']:
        raise ValueError('Producer must be a verified signed commit on protected main')
    jobs = list(api.pages(f"actions/runs/{run['id']}/jobs?filter=all", 'jobs'))
    producers = [j for j in jobs if j['name'] == 'base' and j['run_attempt'] == run['run_attempt']]
    if len(producers) != 1 or producers[0]['status'] != 'completed':
        raise ValueError('No unique completed base producer job')
    artifacts = list(api.pages(f"actions/runs/{run['id']}/artifacts", 'artifacts'))
    diagnostics = [a for a in artifacts if a['name'] == 'dependency-base-diagnostics']
    if len(diagnostics) != 1:
        raise ValueError('Missing original producer diagnostics')
    archive = cache_dir / 'diagnostics.zip'
    cache.download(api, diagnostics[0], archive)
    needed = ['benchmark.json', 'cache-restore.json', 'package-outputs.jsonl', 'toolchain-identity.json', 'build.log']
    original = {}
    with zipfile.ZipFile(archive) as z:
        for name in needed:
            path = 'logs/' + name
            if z.getinfo(path).file_size > 100 * 1024**2:
                raise ValueError('Oversized producer record')
            original[name] = z.read(path)
            (logs / ('original-' + name)).write_bytes(original[name])
    benchmark = json.loads(original['benchmark.json'])
    restored = json.loads(original['cache-restore.json'])
    if (restored.get('schema') != 2 or restored['count'] != 0 or benchmark['restoredBinaries'] != 0
            or not benchmark['currentRunOnly'] or benchmark['verifyOnly'] or benchmark['phase'] != 'base'):
        raise ValueError('Recovery requires a cold source producer with no inherited binary inputs')
    outputs = [json.loads(line) for line in original['package-outputs.jsonl'].decode().splitlines()]
    with api.request(api.base + f"actions/jobs/{producers[0]['id']}/logs") as response:
        job_log = response.read(100 * 1024**2 + 1)
    if len(job_log) > 100 * 1024**2:
        raise ValueError('Oversized original compilation log')
    (logs / 'original-job.log').write_bytes(job_log)
    transcript = job_log.decode('utf-8-sig')
    by_id = {a['id']: a for a in artifacts}
    roots, accepted = [], []
    for item in outputs:
        artifact = by_id[item['artifact']]
        if artifact['name'] != item['name'] or artifact['digest'] != 'sha256:' + item['artifactSha256']:
            raise ValueError('Original package upload identity changed')
        opaque = cache_dir / 'download.zip'
        cache.download(api, artifact, opaque)
        if item['kind'] == 'source':
            package = cache.extract_source(opaque, work / 'downloads/vcpkg', item['abi'])
        else:
            package = cache.extract_package(opaque, cache_dir, item['abi'])
            with zipfile.ZipFile(package) as z:
                paragraphs = z.read('CONTROL').decode().replace('\r\n','\n').split('\n\n')
                fields = [dict(line.split(': ', 1) for line in p.splitlines() if ': ' in line and not line.startswith(' ')) for p in paragraphs]
                core = next(p for p in fields if 'Package' in p and 'Feature' not in p)
                name, version = core['Package'], core['Version']
                if not re.fullmatch('[a-z0-9-]+', name) or name.startswith('qt'):
                    raise ValueError('Recovery is limited to completed non-Qt foundation ports')
                features = sorted({p['Feature'] for p in fields if p.get('Feature') and p['Feature'] != 'core'})
                if not compilation_receipt(transcript, core, features):
                    raise ValueError('No successful individual vcpkg compilation/cache-submission record: ' + name)
                roots.append({'name': name, 'default-features': False, **({'features': features} if features else {})})
        if cache.sha256(package) != item['packageSha256']:
            raise ValueError('Original package bytes changed')
        item['origin'] = {'run': run['id'], 'commit': run['head_sha'], 'job': producers[0]['id'],
                          'namespace': restored['namespace'], 'kind': 'source compilation before later Qt failure'}
        accepted.append(item)
        opaque.unlink()
    if not roots:
        raise ValueError('No independently evidenced completed packages')
    (work / 'recovery-roots.json').write_text(json.dumps(roots, indent=2) + '\n')
    toolchain = json.loads(original['toolchain-identity.json'])
    (logs / 'cache-restore.json').write_text(json.dumps({'schema': 2, 'stages': [{'toolchain': toolchain}],
        'classification': 'raw inputs undergoing ABI and native verification, not an accepted build cache'}, indent=2) + '\n')
    environment = {k: v for k, v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN', 'SECRET', 'PASSWORD', 'CREDENTIAL'))}
    subprocess.run(['pwsh', '-NoProfile', '-File', str(ROOT / 'scripts/build-dependencies.ps1'),
        '-WorkDir', str(work), '-CacheDir', str(cache_dir), '-Phase', 'foundation', '-RequireCache'], env=environment, check=True)
    # --only-binarycaching proves every selected ABI matches the current pinned
    # recipes/compiler; PE/CFG inspection and native crypto/SQL/zlib probes passed.
    current = json.loads((logs / 'toolchain-identity.json').read_text(encoding='utf-8-sig'))
    inputs = {'method': 'verify successful individual source compilations, then current ABI-only installation and native probes',
              'originRun': run['id'], 'originCommit': run['head_sha'], 'originJob': producers[0]['id'],
              'diagnosticArtifact': diagnostics[0]['id'], 'diagnosticSha256': diagnostics[0]['digest'][7:],
              'originalTranscriptSha256': hashlib.sha256(job_log).hexdigest(),
              'namespace': cache.namespace()}
    statement = {'schema': 1, 'identity': {'repository': api.repo, 'workflow': '.github/workflows/verify-dependency-packages.yml',
        'ref': os.environ['GITHUB_REF'], 'commit': os.environ['GITHUB_SHA'], 'run': int(os.environ['GITHUB_RUN_ID']),
        'attempt': int(os.environ['GITHUB_RUN_ATTEMPT']), 'stage': 'foundation', 'namespace': cache.namespace()},
        'toolchain': current, 'inputs': inputs,
        'inputsSha256': hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest(), 'outputs': accepted}
    (logs / 'dependency-stage.json').write_text(json.dumps(statement, indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    main(*sys.argv[1:])
