#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Write candidate metadata only; never change the approved version lock."""
import json
import os
import pathlib
import re
import subprocess


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def main():
    data = json.loads(pathlib.Path('.work/maintenance/candidate.json').read_text())
    source = data['upstream']
    if (source['repository'] != 'https://github.com/nextcloud/desktop.git'
            or not re.fullmatch(r'v\d+\.\d+\.\d+', source['tag'])
            or not re.fullmatch('[a-f0-9]{40}', source['commit'])
            or source['version'] != source['tag'][1:]):
        raise ValueError('Invalid candidate metadata')
    result = os.environ['CANDIDATE_RESULT']
    if result not in ('success', 'failure', 'cancelled', 'skipped'):
        raise ValueError('Invalid build result')
    repository = os.environ['GITHUB_REPOSITORY']
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise ValueError('Invalid repository')
    branch = 'automation/upstream-' + source['tag']
    existing = json.loads(run('gh', 'pr', 'list', '--repo', repository, '--head', branch, '--state', 'all', '--json', 'number'))
    if existing:
        print('Candidate PR already exists; no duplicate or force push.')
        return
    run('git', 'checkout', '-b', branch)
    pathlib.Path('config/candidate.json').write_text(json.dumps(data, indent=2) + '\n')
    run('git', 'config', 'user.name', 'github-actions[bot]')
    run('git', 'config', 'user.email', '41898282+github-actions[bot]@users.noreply.github.com')
    run('git', 'add', '--', 'config/candidate.json')
    run('git', 'commit', '-m', 'chore: review upstream ' + source['tag'])
    run('gh', 'auth', 'setup-git')
    run('git', 'push', 'origin', branch)
    run_url = f'https://github.com/{repository}/actions/runs/{int(os.environ["GITHUB_RUN_ID"])}'
    body = (f'Official stable candidate **{source["tag"]}** at `{source["commit"]}`.\n\n'
            f'Candidate build and verification: **{result}**. [Logs and artifacts]({run_url}).\n\n'
            'Review the ARM64 evidence and dependency compatibility in the proposed JSON. '
            'Compilation applies the existing patches strictly; no patch repairs or test bypasses are automated. '
            'The approved release lock is unchanged. Merging this PR records a candidate; promoting it '
            'requires a separate reviewed lock update, passing tests, device validation and release approval.\n\n'
            'For failures, inspect the first failing stage in build.log, CMakeConfigureLog.yaml, '
            'vcpkg buildtrees logs, ctest.xml and MSI logs. Do not publish failed candidates.\n')
    path = pathlib.Path('.work/maintenance/pr-body.txt')
    path.write_text(body)
    run('gh', 'pr', 'create', '--repo', repository, '--base', os.environ['GITHUB_DEFAULT_BRANCH'],
        '--head', branch, '--title', 'Review Nextcloud Desktop ' + source['tag'], '--body-file', str(path), '--draft')


if __name__ == '__main__':
    main()
