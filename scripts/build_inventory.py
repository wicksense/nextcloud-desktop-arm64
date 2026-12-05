#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Inventory every deployed file and resolve every PE to a concrete build input."""
import collections
import hashlib
import json
import pathlib
import uuid


def digest(path):
    with pathlib.Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def installed(status):
    result = []
    for paragraph in status.split('\n\n'):
        fields = dict(line.split(': ', 1) for line in paragraph.splitlines() if ': ' in line and not line.startswith(' '))
        if fields.get('Status') == 'install ok installed' and 'Feature' not in fields:
            result.append(fields)
    if not result:
        raise ValueError('Empty installed dependency inventory')
    return result


def collect(work, source, lock):
    work = pathlib.Path(work)
    payload = work / 'payload'
    files = sorted(p for p in payload.rglob('*') if p.is_file())
    components, relationships, ownership = [], [], []
    sizes = collections.defaultdict(set)
    for p in files:
        sizes[p.name.lower()].add(p.stat().st_size)
    origins = collections.defaultdict(set)
    app_ref = 'application:nextcloud'
    components.append({'type': 'application', 'name': 'Nextcloud Desktop', 'version': source['version'],
                       'bom-ref': app_ref, 'licenses': [{'expression': 'GPL-2.0-or-later'}],
                       'externalReferences': [{'type': 'vcs', 'url': source['repository'] + '#' + source['commit']}]})
    statuses = installed((work / 'deps/vcpkg/status').read_text())
    ports = {p['Package'] for p in statuses}
    for port in statuses:
        name = port['Package']
        version = port['Version'] + (('#' + port['Port-Version']) if port.get('Port-Version', '0') != '0' else '')
        supplier = work / 'deps/arm64-native/share' / name / 'vcpkg.spdx.json'
        if not supplier.is_file():
            raise ValueError('Missing supplier SBOM for installed port: ' + name)
        spdx = json.loads(supplier.read_text())
        references = [{'type': 'bom', 'url': 'urn:nextcloud-arm64:dependency-sbom:' + name}]
        for package in spdx.get('packages', []):
            location = package.get('downloadLocation', '')
            if location.startswith('https://'):
                references.append({'type': 'distribution', 'url': location,
                    'hashes': [{'alg': c['algorithm'].replace('SHA', 'SHA-'), 'content': c['checksumValue']}
                               for c in package.get('checksums', []) if c['algorithm'] in ('SHA256', 'SHA512')]})
        components.append({'type': 'library', 'bom-ref': 'vcpkg:' + name, 'name': name, 'version': version,
            'purl': 'pkg:vcpkg/' + name + '@' + port['Version'] + '?triplet=' + port['Architecture'],
            'externalReferences': references, 'properties': [
                {'name': 'vcpkg:abi', 'value': port['Abi']},
                {'name': 'supplier:sbom:sha256', 'value': digest(supplier)},
                {'name': 'licensing:review', 'value': 'Retain supplier notices and corresponding source; supplier SPDX may use NOASSERTION.'}]})
    # Qt's own SBOM contains embedded third-party code that a port-level vcpkg
    # inventory cannot describe. Keep original documents and expose packages.
    qt_documents = sorted((work / 'deps/arm64-native').rglob('*.spdx'))
    if 'qtbase' in ports and not qt_documents:
        raise ValueError('Missing native Qt SBOMs for embedded components')
    for document in qt_documents:
        packages, current = [], None
        for line in document.read_text(encoding='utf-8-sig').splitlines():
            if line.startswith('PackageName: '):
                current = {'name': line.split(': ', 1)[1]}
                packages.append(current)
            elif line.startswith(('FileName: ', 'Relationship: ', 'ExternalDocumentRef: ')):
                current = None
            elif current and ': ' in line:
                key, value = line.split(': ', 1)
                if key in ('SPDXID', 'PackageVersion', 'PackageVersionInfo', 'PackageLicenseConcluded', 'PackageLicenseDeclared'):
                    current[key] = value
        for index, package in enumerate(packages):
            component = {'type': 'library', 'bom-ref': f'qt-sbom:{document.name}:{index}', 'name': package['name'],
                'properties': [{'name': 'supplier:qt:document', 'value': document.relative_to(work / 'deps/arm64-native').as_posix()},
                               {'name': 'supplier:qt:document:sha256', 'value': digest(document)},
                               {'name': 'supplier:qt:spdxid', 'value': package.get('SPDXID', 'NOASSERTION')}]}
            version = package.get('PackageVersion') or package.get('PackageVersionInfo')
            if version:
                component['version'] = version
            components.append(component)
    for listing in (work / 'deps/vcpkg/info').glob('*.list'):
        name = listing.name.split('_', 1)[0]
        if name not in ports:
            continue
        for line in listing.read_text().splitlines():
            path = work / 'deps' / line
            if (path.name.lower() in sizes and path.is_file()
                    and path.stat().st_size in sizes[path.name.lower()]):
                origins[digest(path)].add('vcpkg:' + name)
    # These are compiled application assets or unmodified upstream data files.
    for folder in (work / 'stage', work / 'desktop/admin/win/nsi', work / 'client-build/src/gui'):
        for path in folder.rglob('*'):
            if path.name.lower() in sizes and path.is_file() and path.stat().st_size in sizes[path.name.lower()]:
                origins[digest(path)].add(app_ref)
    components.append({'type': 'library', 'bom-ref': 'library:libp11', 'name': 'libp11', 'version': lock['libp11']['version'],
        'licenses': [{'expression': 'LGPL-2.1-or-later'}],
        'hashes': [{'alg': 'SHA-256', 'content': lock['libp11']['sha256']}],
        'externalReferences': [{'type': 'distribution', 'url': lock['libp11']['url']}]})
    for name in ('libp11.dll', 'pkcs11.dll', 'pkcs11prov.dll'):
        origins[digest(work / 'libp11/src' / name)].add('library:libp11')
    microsoft = json.loads((work / 'logs/microsoft-suppliers.json').read_text(encoding='utf-8-sig'))
    microsoft_refs = {}
    for record in microsoft:
        ref = 'supplier:' + record['component']
        origins[record['sha256']].add(ref)
        microsoft_refs[ref] = {'type': 'library', 'bom-ref': ref, 'name': record['component'],
            'version': record['version'], 'supplier': {'name': 'Microsoft Corporation'},
            'properties': [{'name': 'supplier:terms', 'value': 'Proprietary; see Microsoft-NOTICES.txt and installed redistribution terms.'}]}
    components.extend(microsoft_refs.values())
    for package in lock['wix']['packages']:
        components.append({'type': 'framework', 'bom-ref': 'wix:' + package['id'], 'name': package['id'],
            'version': lock['wix']['version'], 'licenses': [{'expression': 'MS-RL'}],
            'hashes': [{'alg': 'SHA-256', 'content': package['sha256']}],
            'externalReferences': [{'type': 'distribution', 'url': package['url']}]})
    refs = {c['bom-ref'] for c in components}
    owned_files = collections.defaultdict(list)
    for path in files:
        relative, checksum = path.relative_to(payload).as_posix(), digest(path)
        owners = sorted(origins.get(checksum, set()))
        pe = path.suffix.lower() in ('.exe', '.dll', '.drv', '.pyd')
        if pe and not owners:
            raise ValueError('Unresolved runtime provenance: ' + relative)
        ref = 'file:payload/' + relative
        components.append({'type': 'file', 'bom-ref': ref, 'name': relative,
                           'hashes': [{'alg': 'SHA-256', 'content': checksum}]})
        ownership.append({'path': relative, 'sha256': checksum, 'pe': pe, 'components': owners,
                          'classification': 'runtime' if pe else 'data/notice'})
        for owner in owners:
            owned_files[owner].append(ref)
    for path in sorted((work / 'msi-binaries').glob('*.dll')):
        ref = 'file:msi-binaries/' + path.name
        owner = app_ref if path.name == 'NCMsiHelper.bin.dll' else ('wix:wixtoolset.ui.wixext' if 'WixUiCa' in path.name else 'wix:wixtoolset.util.wixext')
        components.append({'type': 'file', 'bom-ref': ref, 'name': 'msi-binaries/' + path.name,
                           'hashes': [{'alg': 'SHA-256', 'content': digest(path)}]})
        owned_files[owner].append(ref)
    runtime_refs = {owner for item in ownership if item['pe'] for owner in item['components']}
    owned_files[app_ref].extend(sorted(runtime_refs - {app_ref}))
    for component in components:
        if component['type'] != 'file':
            component.setdefault('properties', []).append({'name': 'inventory:role',
                'value': 'runtime' if component['bom-ref'] in runtime_refs else 'build or data/notice supplier'})
    for owner, children in owned_files.items():
        relationships.append({'ref': owner, 'dependsOn': sorted(set(children))})
    relationships.append({'ref': 'build:installer', 'dependsOn': sorted(refs)})
    components.append({'type': 'application', 'bom-ref': 'build:installer', 'name': 'Unofficial ARM64 installer', 'version': source['version']})
    bom = {'bomFormat': 'CycloneDX', 'specVersion': '1.6', 'serialNumber': 'urn:uuid:' + str(uuid.uuid4()), 'version': 1,
           'metadata': {'component': {'type': 'application', 'bom-ref': 'candidate:bundle', 'name': 'Nextcloud Desktop ARM64 evaluation candidate', 'version': source['version']},
                        'properties': [{'name': 'inventory:scope', 'value': 'All deployed payload files, embedded native MSI actions and installed build dependencies. Not vulnerability or licence clearance.'}]},
           'components': components, 'dependencies': relationships}
    return bom, ownership


def offline_schema(project):
    folder = pathlib.Path(project) / 'config/schemas'
    pins = json.loads((folder / 'provenance.json').read_text())
    for name, expected in pins['files'].items():
        if digest(folder / name) != expected:
            raise ValueError('Pinned SBOM schema hash mismatch: ' + name)
    def rewrite(value, prefix=''):
        if isinstance(value, dict):
            result = {}
            for key, item in value.items():
                if key == '$id' and prefix:
                    continue
                if key == '$ref':
                    for external, local in [('spdx.schema.json', '_spdx'), ('jsf-0.82.schema.json', '_jsf')]:
                        if item.startswith(external):
                            item = '#/definitions/' + local + item[len(external):].removeprefix('#')
                    if prefix and item.startswith('#/'):
                        item = prefix + item[1:]
                result[key] = rewrite(item, prefix)
            return result
        if isinstance(value, list):
            return [rewrite(item, prefix) for item in value]
        return value
    root = rewrite(json.loads((folder / 'bom-1.6.schema.json').read_text()))
    for filename, name in [('spdx.schema.json', '_spdx'), ('jsf-0.82.schema.json', '_jsf')]:
        root['definitions'][name] = rewrite(json.loads((folder / filename).read_text()), '#/definitions/' + name)
    return root


if __name__ == '__main__':
    import sys
    pathlib.Path(sys.argv[2]).write_text(json.dumps(offline_schema(sys.argv[1])))
