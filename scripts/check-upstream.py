#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Read-only release discovery; outputs candidate data, never edits approval pins."""
import argparse
import datetime
import json
import os
import pathlib
import re
import urllib.error
import urllib.parse
import urllib.request

STABLE = re.compile(r'^v(\d+)\.(\d+)\.(\d+)$')
OFFICIAL = 'https://api.github.com/repos/nextcloud/desktop'


def stable_release(releases):
    candidates = [r for r in releases if not r.get('draft') and not r.get('prerelease') and STABLE.fullmatch(r['tag_name'])]
    return max(candidates, key=lambda r: tuple(map(int, STABLE.fullmatch(r['tag_name']).groups())), default=None)


def get(url, as_json=True):
    headers = {'User-Agent': 'nextcloud-arm64-source-review', 'Accept': 'application/vnd.github+json' if as_json else 'text/plain'}
    # Never forward the repository token to raw.githubusercontent or download hosts.
    if urllib.parse.urlsplit(url).hostname == 'api.github.com' and os.getenv('GH_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GH_TOKEN']
    class Redirects(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, request, fp, code, message, response_headers, target):
            redirected = super().redirect_request(request, fp, code, message, response_headers, target)
            if urllib.parse.urlsplit(target).scheme != 'https':
                raise ValueError('Refusing an HTTPS downgrade')
            if redirected and urllib.parse.urlsplit(target).hostname != urllib.parse.urlsplit(request.full_url).hostname:
                redirected.remove_header('Authorization')
            return redirected

    opener = urllib.request.build_opener(Redirects())
    with opener.open(urllib.request.Request(url, headers=headers), timeout=60) as response:
        data = response.read()
    return json.loads(data) if as_json else data.decode()


def resolve_tag(tag):
    obj = get(OFFICIAL + '/git/ref/tags/' + urllib.parse.quote(tag, safe=''))['object']
    for _ in range(5):
        if obj['type'] == 'commit':
            if not re.fullmatch('[a-f0-9]{40}', obj['sha']):
                raise ValueError('Malformed upstream commit')
            return obj['sha']
        if obj['type'] != 'tag':
            raise ValueError('Tag points to unsupported object')
        obj = get(OFFICIAL + '/git/tags/' + obj['sha'])['object']
    raise ValueError('Excessive tag indirection')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', default='.work/maintenance')
    parser.add_argument('--repository', default=os.getenv('GITHUB_REPOSITORY', ''))
    args = parser.parse_args()
    project = pathlib.Path(__file__).resolve().parent.parent
    approved = json.loads((project / 'config/versions.json').read_text())['upstream']
    # GitHub's canonical latest stable release, plus the first release page to
    # avoid an older maintenance branch being mistaken for the newest version.
    releases = get(OFFICIAL + '/releases?per_page=100')
    releases.append(get(OFFICIAL + '/releases/latest'))
    latest = stable_release(releases)
    if not latest:
        raise ValueError('No stable official release found')
    tag = latest['tag_name']
    commit = resolve_tag(tag)
    if tag == approved['tag'] and commit != approved['commit']:
        raise ValueError('Approved upstream tag moved: manual security review required')
    raw = f'https://raw.githubusercontent.com/nextcloud/desktop/{commit}/'
    windows_index = get('https://download.nextcloud.com/desktop/releases/Windows/', False)
    arm_asset = any(re.search(r'(arm64|aarch64).*\.(msi|exe)$', a['name'], re.I) for a in latest['assets'])
    arm_download = bool(re.search(r'Nextcloud-' + re.escape(tag[1:]) + r'[^"<>]*?(arm64|aarch64)[^"<>]*?\.(msi|exe)', windows_index, re.I))
    missing_paths = []

    def advisory_source(path):
        try:
            return get(raw + path, False)
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            missing_paths.append(path)
            return ''

    installer_code = advisory_source('admin/win/msi/CMakeLists.txt')
    workflow_code = advisory_source('.github/workflows/windows-build-and-test.yml')
    issue = get(OFFICIAL + '/issues/1677')
    evidence = {'githubArm64Asset': arm_asset, 'officialArm64Download': arm_download,
                'arm64InstallerSourceMarker': 'arm64' in installer_code.lower(),
                'arm64RunnerSourceMarker': 'windows-11-arm' in workflow_code,
                'missingAdvisorySourcePaths': missing_paths,
                'issue1677State': issue['state'],
                'conclusion': 'Possible upstream ARM64 support: maintainer review required' if arm_asset or arm_download or issue['state'] == 'closed' else 'No official ARM64 artifact observed; source markers are advisory'}
    candidate = {'schema': 1, 'upstream': {'repository': approved['repository'], 'tag': tag, 'version': tag[1:], 'commit': commit},
                 'releaseUrl': latest['html_url'], 'publishedAt': latest['published_at'],
                 'arm64Evidence': evidence, 'dependencyPolicy': 'Retain approved dependency pins; review compatibility before promotion.'}
    is_new = tuple(map(int, STABLE.fullmatch(tag).groups())) > tuple(map(int, STABLE.fullmatch(approved['tag']).groups()))
    existing = False
    reserved = False
    if is_new and args.repository:
        if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', args.repository):
            raise ValueError('Invalid repository name')
        owner = args.repository.split('/')[0]
        query = urllib.parse.urlencode({'state': 'all', 'head': owner + ':automation/upstream-' + tag})
        existing = bool(get(f'https://api.github.com/repos/{args.repository}/pulls?{query}'))
        try:
            get(f'https://api.github.com/repos/{args.repository}/git/ref/heads/automation/upstream-{tag}')
            reserved = True
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise

    directory = pathlib.Path(args.output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'candidate.json').write_text(json.dumps(candidate, indent=2) + '\n')
    (directory / 'report.json').write_text(json.dumps({'checkedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'approved': approved, 'latest': candidate, 'newStable': is_new, 'existingCandidatePR': existing, 'reservedCandidateBranch': reserved}, indent=2) + '\n')
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
            stream.write(f'candidate={str(is_new and not existing and not reserved).lower()}\ntag={tag}\ncommit={commit}\n')
    print(json.dumps({'tag': tag, 'commit': commit, 'newCandidate': is_new and not existing and not reserved, 'arm64': evidence}, indent=2))


if __name__ == '__main__':
    main()
