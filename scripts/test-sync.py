#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Opt-in synthetic sync test against a dedicated isolated Nextcloud account."""
import argparse
import base64
import hashlib
import os
import pathlib
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--client', required=True, help='Verified native nextcloudcmd.exe')
    parser.add_argument('--url', required=True, help='Isolated server base URL, using a valid HTTPS certificate')
    parser.add_argument('--acknowledge-isolated-test-server', action='store_true', required=True)
    args = parser.parse_args()
    server = urllib.parse.urlsplit(args.url)
    if server.scheme != 'https' or not server.hostname or server.username or server.password or server.query or server.fragment:
        raise ValueError('Use an HTTPS base URL with normal certificate validation and no embedded credentials')
    user, password = os.environ['NC_TEST_USER'], os.environ['NC_TEST_PASSWORD']
    remote_name = 'arm64-ci-' + uuid.uuid4().hex
    root = args.url.rstrip('/')
    dav = root + '/remote.php/dav/files/' + urllib.parse.quote(user, safe='') + '/' + remote_name
    auth = 'Basic ' + base64.b64encode((user + ':' + password).encode()).decode()

    class NoRedirects(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            # Do not forward test credentials, even to another HTTPS origin.
            return None

    opener = urllib.request.build_opener(NoRedirects())

    def request(method, name='', data=None, expected=(200, 201, 204)):
        url = dav + ('/' + urllib.parse.quote(name, safe='') if name else '')
        req = urllib.request.Request(url, data=data, method=method, headers={'Authorization': auth})
        try:
            with opener.open(req, timeout=60) as response:
                if response.status not in expected:
                    raise RuntimeError(f'Unexpected WebDAV status {response.status}')
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code in expected:
                return b''
            raise RuntimeError(f'WebDAV {method} failed: HTTP {error.code}') from None

    request('MKCOL')
    try:
        with tempfile.TemporaryDirectory(prefix='nc-arm64-integration-') as work:
            local = pathlib.Path(work) / 'sync'
            local.mkdir()
            profile = pathlib.Path(work) / 'profile'
            profile.mkdir()
            env = dict(os.environ, NC_USER=user, NC_PASSWORD=password)

            def sync():
                result = subprocess.run([args.client, '--non-interactive', '--silent', '--confdir', str(profile),
                    '--path', '/' + remote_name, str(local), root], env=env, capture_output=True, timeout=300)
                if result.returncode:
                    # Never print captured application logs or credentials in CI.
                    raise RuntimeError(f'nextcloudcmd failed: exit {result.returncode}')

            upload = os.urandom(8 * 1024 * 1024)
            (local / 'upload.bin').write_bytes(upload)
            sync()
            if hashlib.sha256(request('GET', 'upload.bin')).digest() != hashlib.sha256(upload).digest():
                raise RuntimeError('Upload checksum mismatch')
            download = os.urandom(262144)
            request('PUT', 'download.bin', download)
            sync()
            if (local / 'download.bin').read_bytes() != download:
                raise RuntimeError('Download mismatch')
            modified = os.urandom(131072)
            (local / 'upload.bin').write_bytes(modified)
            sync()
            if request('GET', 'upload.bin') != modified:
                raise RuntimeError('Modification mismatch')
            request('DELETE', 'download.bin')
            sync()
            if (local / 'download.bin').exists():
                raise RuntimeError('Remote deletion did not propagate')
            (local / 'upload.bin').unlink()
            sync()
            request('GET', 'upload.bin', expected=(404,))
        print('Synthetic upload/download/modification/deletion checks passed. GUI/VFS/Explorer remain separate tests.')
    finally:
        request('DELETE', expected=(200, 204, 404))


if __name__ == '__main__':
    main()
