#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Reserve a candidate before compiling; update its existing draft with results."""
import base64
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile


def api(repository, path, method='GET', body=None):
    command = ['gh', 'api', '--method', method, 'repos/' + repository + '/' + path]
    if body is None:
        return json.loads(subprocess.check_output(command, text=True))
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', delete=False) as stream:
        json.dump(body, stream)
        name = stream.name
    try:
        return json.loads(subprocess.check_output(command + ['--input', name], text=True))
    finally:
        pathlib.Path(name).unlink()


def main():
    data = json.loads(pathlib.Path('.work/maintenance/candidate.json').read_text())
    source = data['upstream']
    if (source['repository'] != 'https://github.com/nextcloud/desktop.git'
            or not re.fullmatch(r'v\d+\.\d+\.\d+', source['tag'])
            or not re.fullmatch('[a-f0-9]{40}', source['commit']) or source['version'] != source['tag'][1:]):
        raise ValueError('Invalid candidate metadata')
    repository = os.environ['GITHUB_REPOSITORY']
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository) or os.environ['GITHUB_REF'] != 'refs/heads/main':
        raise ValueError('Only protected default-branch code can record candidates')
    branch = 'automation/upstream-' + source['tag']
    result = os.environ['CANDIDATE_RESULT']
    if result not in ('pending', 'success', 'failure', 'cancelled', 'skipped'):
        raise ValueError('Invalid candidate result')
    run_url = f'https://github.com/{repository}/actions/runs/{int(os.environ["GITHUB_RUN_ID"])}'
    body = (f'Official stable candidate **{source["tag"]}** at `{source["commit"]}`.\n\n'
            f'Candidate build and verification: **{result}**. [Stages, diagnostics and artifacts]({run_url}).\n\n'
            'This reserved candidate will not be automatically rebuilt each day, including after a failure. '
            'Investigate the first failing stage and retry deliberately. Patches and tests are never bypassed. '
            'The approved upstream lock is unchanged. Merging candidate metadata does not approve promotion, installation or publication.\n')
    owner = repository.split('/')[0]
    prs = api(repository, 'pulls?state=all&head=' + owner + ':' + branch)
    if result == 'pending':
        if prs:
            print('Candidate already reserved; no duplicate build.')
            return
        base = api(repository, 'git/ref/heads/main')['object']['sha']
        # Creation is atomic; an existing reservation fails instead of overwriting.
        api(repository, 'git/refs', 'POST', {'ref': 'refs/heads/' + branch, 'sha': base})
        content = {'message': 'chore: reserve upstream ' + source['tag'], 'branch': branch,
                   'content': base64.b64encode((json.dumps(data, indent=2) + '\n').encode()).decode()}
        current = subprocess.run(['gh', 'api', 'repos/' + repository + '/contents/config/candidate.json?ref=main'],
                                 text=True, capture_output=True)
        if current.returncode == 0:
            content['sha'] = json.loads(current.stdout)['sha']
        api(repository, 'contents/config/candidate.json', 'PUT', content)
        api(repository, 'pulls', 'POST', {'head': branch, 'base': 'main', 'draft': True,
            'title': 'Review Nextcloud Desktop ' + source['tag'], 'body': body})
    else:
        if len(prs) != 1 or prs[0]['state'] != 'open':
            raise ValueError('Candidate reservation has no unique open PR; inspect the durable branch before retrying')
        api(repository, 'pulls/' + str(prs[0]['number']), 'PATCH', {'body': body})


if __name__ == '__main__':
    main()
