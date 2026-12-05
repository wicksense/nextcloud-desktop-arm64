#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Collect build inventory, supplier SBOMs, corresponding source and hashes."""
import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import uuid
import zipfile
from build_inventory import collect, installed


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def source_materials(work, supplier_sboms):
    """Require exact source-resource bytes, including separately listed notices.

    vcpkg's Meson SBOM lists COPYING separately from its source tarball. The
    per-archive cache preserves the tarball containing the original notice.
    Recover only an exact SPDX-pinned SHA-512 match from a regular archive
    member; never substitute a URL, filename or reformatted installed notice.
    """
    work = pathlib.Path(work)
    archive_hashes = {}
    for archive in sorted((work / 'downloads').rglob('*')):
        if archive.is_file():
            with archive.open('rb') as stream:
                checksum = hashlib.file_digest(stream, 'sha512').hexdigest()
            archive_hashes[checksum] = archive.relative_to(work).as_posix()
    resources = []
    for supplier in supplier_sboms:
        for package in json.loads(supplier.read_text()).get('packages', []):
            if not package.get('downloadLocation', '').startswith('https://'):
                continue
            for checksum in package.get('checksums', []):
                if checksum['algorithm'] == 'SHA512':
                    value = checksum['checksumValue']
                    if not re.fullmatch('[a-f0-9]{128}', value):
                        raise ValueError('Invalid source-resource SHA-512: ' + package['name'])
                    resources.append((supplier.parent.name, package, value))
    missing = {value for _, _, value in resources} - archive_hashes.keys()
    retained = {}
    def retain(stream, origin):
        data = stream.read(16 * 1024**2 + 1)
        if len(data) > 16 * 1024**2:
            raise ValueError('Oversized supplemental source resource')
        checksum = hashlib.sha512(data).hexdigest()
        if checksum in missing:
            target = work / 'downloads/supplier-resources' / checksum
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            archive_hashes[checksum] = target.relative_to(work).as_posix()
            retained[checksum] = origin
            missing.remove(checksum)

    # Inspect streams only: no archive member path is extracted or executed.
    for path in sorted((work / 'downloads').rglob('*')) if missing else []:
        if not missing:
            break
        if not path.is_file():
            continue
        origin = path.relative_to(work).as_posix() + '!'
        if path.name.endswith(('.tar.gz', '.tar.xz', '.tar.bz2', '.tgz', '.tar', '.tar.zst')):
            with tarfile.open(path, 'r|*') as archive:
                count, expanded = 0, 0
                for entry in archive:
                    count += 1
                    expanded += entry.size
                    if count > 200000 or expanded > 12 * 1024**3:
                        raise ValueError('Excessive source archive size')
                    if entry.isfile() and entry.size <= 16 * 1024**2:
                        with archive.extractfile(entry) as stream:
                            retain(stream, origin + entry.name)
                    if not missing:
                        break
        elif zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                entries = archive.infolist()
                if len(entries) > 200000 or sum(e.file_size for e in entries) > 12 * 1024**3:
                    raise ValueError('Excessive source archive size')
                for entry in entries:
                    kind = (entry.external_attr >> 16) & 0o170000
                    if not entry.is_dir() and kind in (0, 0o100000) and entry.file_size <= 16 * 1024**2:
                        with archive.open(entry) as stream:
                            retain(stream, origin + entry.filename)
                    if not missing:
                        break
    materials = []
    for port, package, checksum in resources:
        actual = archive_hashes.get(checksum)
        if not actual:
            raise ValueError('Missing corresponding source archive: ' + package['name'])
        record = {'port': port, 'source': package['downloadLocation'],
                  'path': actual, 'sha512': checksum}
        if checksum in retained:
            record['retainedFrom'] = retained[checksum]
        materials.append(record)
    return materials


def main(work, project):
    work, project = pathlib.Path(work), pathlib.Path(project)
    out = work / 'output'
    verification = json.loads((out / 'verification.json').read_text(encoding='utf-8-sig'))
    if any(verification[key] != 'passed' for key in ('architecture', 'imports', 'version', 'cabinet', 'install', 'startupOffscreen', 'uninstall')):
        raise ValueError('Verification incomplete')
    lock = json.loads((project / 'config/versions.json').read_text())
    source = json.loads((work / 'source-lock.json').read_text(encoding='utf-8-sig'))
    shutil.copyfile(work / 'source-lock.json', out / 'source-lock.json')
    shutil.copyfile(project / 'config/versions.json', out / 'toolchain-lock.json')
    shutil.copyfile(project / 'patches/manifest.json', out / 'patch-manifest.json')
    for name in ('cache-restore.json', 'dependency-timing.json'):
        if (work / 'logs' / name).exists():
            shutil.copyfile(work / 'logs' / name, out / name)
    authoring = out / 'installer-authoring'
    authoring.mkdir(exist_ok=True)
    for p in sorted((work / 'msi-sources').iterdir()):
        if p.is_file() and p.suffix.lower() in ('.wxs', '.wxi', '.wxl', '.js', '.vbs'):
            shutil.copyfile(p, authoring / p.name)
    diff = subprocess.check_output(['git', '-C', str(work / 'desktop'), 'diff', '--binary'])
    (out / 'applied-nextcloud.patch').write_bytes(diff)
    status = (work / 'deps/vcpkg/status').read_text()
    (out / 'vcpkg-status.txt').write_text(status)
    sboms = out / 'dependency-sboms'
    sboms.mkdir(exist_ok=True)
    supplier_sboms = sorted((work / 'deps/arm64-native/share').glob('*/vcpkg.spdx.json'))
    if not supplier_sboms:
        raise ValueError('No supplier SBOMs generated by vcpkg')
    for p in supplier_sboms:
        shutil.copyfile(p, sboms / (p.parent.name + '.spdx.json'))
    for document in sorted((work / 'deps/arm64-native').rglob('*.spdx')):
        target = sboms / 'qt-native' / document.relative_to(work / 'deps/arm64-native')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(document, target)
    # Every listed resource must be retained in downloads and hence the bundle.
    materials = source_materials(work, supplier_sboms)
    if digest(work / 'downloads/libp11.tar.gz') != lock['libp11']['sha256']:
        raise ValueError('libp11 corresponding source differs from lock')
    (out / 'source-materials.json').write_text(json.dumps(materials, indent=2) + '\n')
    bom, runtime = collect(work, source, lock)
    (out / 'sbom.cdx.json').write_text(json.dumps(bom, indent=2) + '\n')
    (out / 'runtime-ownership.json').write_text(json.dumps(runtime, indent=2) + '\n')
    # Check schema and inventory closure before claiming a complete bundle.
    subprocess.run(['pwsh', '-NoProfile', '-File', str(project / 'scripts/validate-evidence.ps1'),
                    '-WorkDir', str(work)], check=True)
    evidence = out / 'build-evidence'
    evidence.mkdir(exist_ok=True)
    for path in sorted((work / 'logs').rglob('*')):
        if path.is_file() and path.suffix.lower() in ('.json', '.jsonl', '.xml', '.log', '.txt'):
            target = evidence / path.relative_to(work / 'logs')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    (out / 'build-status.json').write_text(json.dumps({
        'sourceCandidate': source['candidate'], 'releaseApproved': lock['policy']['releaseApproved'],
        'physicalDevice': 'not performed', 'liveSync': 'not performed',
        'classification': 'evaluation candidate; build verification is not installation approval'}, indent=2) + '\n')
    # Complete local source inputs are retained for redistribution review. The
    # upstream source tree is copied only to an artifact, never into this repo.
    source_bundle = out / 'corresponding-source.tar.gz'
    def source_filter(info):
        if '__pycache__' in pathlib.PurePosixPath(info.name).parts or info.name.endswith(('.pyc', '.partial')):
            return None
        return info

    with tarfile.open(source_bundle, 'w:gz') as archive:
        tracked = subprocess.check_output(['git', '-C', str(work / 'desktop'), 'ls-files', '-z']).decode().split('\0')
        for name in filter(None, tracked):
            archive.add(work / 'desktop' / name, arcname='desktop/' + name, recursive=False)
        # Only tracked orchestration inputs; never local scratch or credentials.
        orchestration = subprocess.check_output(['git', '-C', str(project), 'ls-files', '-z']).decode().split('\0')
        for name in filter(None, orchestration):
            archive.add(project / name, arcname='orchestration/' + name, recursive=False, filter=source_filter)
        subprocess.run(['git', '-C', str(work / 'vcpkg'), 'archive', '--format=tar',
                        '--output=' + str(work / 'registry-recipes.tar'), 'HEAD'], check=True)
        archive.add(work / 'registry-recipes.tar', arcname='registry-recipes.tar')
        for recipe in sorted(work.glob('*-recipe.tar')):
            archive.add(recipe, arcname='recipes/' + recipe.name)
        archive.add(work / 'overlay', arcname='overlay')
        archive.add(work / 'downloads', arcname='downloads')
        wix_files = subprocess.check_output(['git', '-C', str(work / 'wix-source'), 'ls-files', '-z']).decode().split('\0')
        for name in filter(None, wix_files):
            archive.add(work / 'wix-source' / name, arcname='wix/' + name, recursive=False)
        archive.add(out / 'toolchain-lock.json', arcname='toolchain-lock.json')
    source_files = []
    with tarfile.open(source_bundle, 'r:gz') as archive:
        for entry in archive:
            if entry.isfile():
                stream = archive.extractfile(entry)
                source_files.append({'path': entry.name, 'sha256': hashlib.file_digest(stream, 'sha256').hexdigest(), 'bytes': entry.size})
    (out / 'source-inventory.json').write_text(json.dumps(source_files, indent=2) + '\n')
    subjects = [{'name': p.relative_to(out).as_posix(), 'digest': {'sha256': digest(p)}} for p in sorted(out.rglob('*')) if p.is_file()]
    # This unsigned statement records facts. GitHub's separate attestation job
    # supplies cryptographic runner identity for the encompassing ZIP.
    provenance = {'_type': 'https://in-toto.io/Statement/v1', 'subject': subjects,
        'predicateType': 'https://slsa.dev/provenance/v1', 'predicate': {
            'buildDefinition': {'buildType': 'https://github.com/nextcloud/desktop#unofficial-arm64-orchestration',
                'externalParameters': {'source': source, 'dependencies': lock, 'patches': json.loads((project / 'patches/manifest.json').read_text())},
                'internalParameters': {'checkpoint': json.loads((work / 'logs/compiled-checkpoint.json').read_text(encoding='utf-8-sig')),
                    'dependencyStages': json.loads((work / 'logs/cache-restore.json').read_text()) if (work / 'logs/cache-restore.json').exists() else 'built from source in this run'},
                'resolvedDependencies': [{'uri': source['repository'], 'digest': {'gitCommit': source['commit']}},
                    {'uri': lock['vcpkg']['repository'], 'digest': {'gitCommit': lock['vcpkg']['commit']}},
                    {'uri': 'https://github.com/wixtoolset/wix.git', 'digest': {'gitCommit': lock['wix']['sourceCommit']}}]},
            'runDetails': {'builder': {'id': 'local-unattested' if not os.getenv('GITHUB_RUN_ID') else 'https://github.com/' + os.getenv('GITHUB_REPOSITORY', '') + '/actions'},
                'metadata': {'invocationId': os.getenv('GITHUB_RUN_ID', 'local'), 'finishedOn': datetime.datetime.now(datetime.timezone.utc).isoformat()},
                'byproducts': [{'name': 'orchestration-commit', 'value': os.getenv('GITHUB_SHA', 'unrecorded-local-workspace')}]}}}
    (out / 'provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')
    files = sorted(p for p in out.rglob('*') if p.is_file())
    (out / 'SHA256SUMS.txt').write_text(''.join(f'{digest(p)}  {p.relative_to(out).as_posix()}\n' for p in files))
    with zipfile.ZipFile(work / 'verified-build.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for p in sorted(out.rglob('*')):
            if p.is_file():
                archive.write(p, p.relative_to(out).as_posix())


if __name__ == '__main__':
    main(*sys.argv[1:])
