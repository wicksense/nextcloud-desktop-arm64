#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Bind dependency outputs to successful compilation stages and signed identities.

The sealer runs on a separate runner with OIDC permission. It never executes a
dependency binary. A failed later stage does not invalidate an earlier seal.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dependency_cache', ROOT / 'scripts/dependency-cache.py')
cache = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cache)
STEPS = {'base': 'Qt Base and native foundation packages',
         'icons': 'Source Qt SVG and validate the bounded offscreen renderer',
         'qml': 'QML, Quick, controls and shader tools',
         'full': 'Remaining Qt, KDE, credential and test dependencies',
         'warm': 'Benchmark fresh-runner cache restore without source fallback'}


def read(path):
    return json.loads(pathlib.Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    pathlib.Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def validate_identity(statement, run, phase, repository, namespace):
    expected = {'repository': repository, 'workflow': '.github/workflows/build-dependencies.yml',
                'ref': 'refs/heads/main', 'commit': run['head_sha'], 'run': run['id'],
                'attempt': run['run_attempt'], 'stage': phase, 'namespace': namespace}
    if statement.get('schema') != 1 or statement.get('identity') != expected:
        raise ValueError('Dependency stage identity/configuration mismatch')
    if not statement.get('toolchain', {}).get('compilerFiles'):
        raise ValueError('Missing compiler binary fingerprints')
    if not re.fullmatch(r'[a-f0-9]{64}', statement.get('inputsSha256', '')):
        raise ValueError('Missing dependency input digest')


def successful_stage(jobs, phase, attempt):
    jobs = [j for j in jobs if j['name'] == phase and j.get('run_attempt') == attempt]
    return (len(jobs) == 1 and jobs[0].get('conclusion') == 'success'
            and any(s['name'] == STEPS[phase] and s['conclusion'] == 'success' for s in jobs[0]['steps']))


def verify_attestation(path, repository, commit, run_id, bundle):
    # Full ref and exact source digest close the branch/tag short-name ambiguity.
    result = subprocess.check_output(['gh', 'attestation', 'verify', str(path), '--repo', repository,
        '--bundle', str(bundle), '--signer-workflow', repository + '/.github/workflows/build-dependencies.yml',
        '--source-ref', 'refs/heads/main', '--source-digest', commit,
        '--deny-self-hosted-runners', '--format', 'json'], text=True)
    verified = json.loads(result)
    expected = f'https://github.com/{repository}/actions/runs/{run_id}'
    # Require the verifier's authenticated statement, not arbitrary bundle JSON.
    statements = [v['verificationResult']['statement'] for v in verified]
    if not any(s.get('predicate', {}).get('runDetails', {}).get('metadata', {}).get('invocationId', '').split('/attempts/')[0] == expected
               for s in statements):
        raise ValueError('Attestation invocation does not identify the selected producer run')
    return verified


def seal(path, phase):
    api = cache.GitHub()
    run_id = int(os.environ['GITHUB_RUN_ID'])
    run = api.json(f'actions/runs/{run_id}')
    statement = read(path)
    validate_identity(statement, run, phase, api.repo, cache.namespace())
    if os.environ.get('GITHUB_REF') != 'refs/heads/main' or run['event'] != 'workflow_dispatch':
        raise ValueError('Only default-branch dependency dispatches can be sealed')
    jobs = list(api.pages(f'actions/runs/{run_id}/jobs?filter=all', 'jobs'))
    if not successful_stage(jobs, phase, run['run_attempt']):
        raise ValueError('The individual dependency compilation stage did not succeed')
    artifacts = {a['id']: a for a in api.pages(f'actions/runs/{run_id}/artifacts', 'artifacts')}
    for item in statement['outputs']:
        artifact = artifacts[item['artifact']]
        if (artifact['expired'] or artifact['name'] != item['name']
                or artifact['digest'] != 'sha256:' + item['artifactSha256']):
            raise ValueError('Uploaded package identity/digest changed before sealing')
    # This inspected file is the subject of the official attestation action.
    write(path, statement)


def check_toolchain(work):
    work = pathlib.Path(work)
    restored = read(work / 'logs/cache-restore.json')
    actual = read(work / 'logs/toolchain-identity.json')
    if not restored['stages']:
        raise ValueError('No attested dependency stages restored')
    for stage in restored['stages']:
        for key in ('compilerFiles', 'vcToolsVersion', 'windowsSdkVersion', 'host', 'target', 'configuration', 'tripletSha256'):
            if stage['toolchain'][key] != actual[key]:
                raise ValueError('Cached dependency compiler/configuration mismatch: ' + key)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--check-toolchain':
        check_toolchain(sys.argv[2])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('statement')
        parser.add_argument('--phase', required=True, choices=STEPS)
        args = parser.parse_args()
        seal(args.statement, args.phase)
