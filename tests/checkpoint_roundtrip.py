# SPDX-License-Identifier: GPL-2.0-or-later
"""Native diagnostic fixture only; never creates an application attestation."""
import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('checkpoint', ROOT / 'scripts/checkpoint.py')
checkpoint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checkpoint)


def inventory(root):
    result = {}
    for directory, folders, names in os.walk(root, followlinks=False):
        folders[:] = [name for name in folders if checkpoint.checkpoint_filter(
            tarfile.TarInfo((pathlib.Path(directory) / name).relative_to(root).as_posix()))]
        for name in names:
            path = pathlib.Path(directory) / name
            relative = path.relative_to(root).as_posix()
            if checkpoint.checkpoint_filter(tarfile.TarInfo(relative)):
                if path.is_symlink():
                    result[relative] = {'link': os.readlink(path)}
                else:
                    with path.open('rb') as stream:
                        result[relative] = {'sha256': hashlib.file_digest(stream, 'sha256').hexdigest(), 'bytes': path.stat().st_size}
    return result


def main(work):
    work = pathlib.Path(work).resolve()
    fixture = work / 'client-build/fixture space 日本語'
    fixture.mkdir(parents=True)
    long_path = fixture
    for index in range(6):
        long_path /= 'long-component-' + str(index) + '-' + 'x' * 35
    long_path.mkdir(parents=True)
    (long_path / 'readonly-é.txt').write_bytes(b'Checkpoint Unicode/long/read-only fixture\r\n')
    os.chmod(long_path / 'readonly-é.txt', 0o444)
    with (fixture / 'representative-object.bin').open('wb') as stream:
        for _ in range(64):
            stream.write(os.urandom(1024 * 1024))
    (fixture / 'empty-directory').mkdir()
    for relative in ('vcpkg/buildtrees', 'vcpkg/packages'):
        path = work / relative
        path.mkdir(parents=True, exist_ok=True)
        (path / 'excluded-fixture.txt').write_text('Redundant staging fixture')
    expected = inventory(work)
    archive = work.parent / 'checkpoint-fixture.tar.gz'
    checksum = checkpoint.archive_workspace(work, archive)
    creation = json.loads((work / 'logs/checkpoint-archive.json').read_text())
    wrong_destination = work.parent / 'checkpoint-wrong-digest'
    try:
        checkpoint.extract_checked_archive(archive, wrong_destination, '0' * 64)
    except ValueError:
        pass
    else:
        raise AssertionError('A wrong checkpoint digest was accepted')
    assert not wrong_destination.exists(), 'Wrong digest caused filesystem writes'
    original = work.with_name(work.name + '-original')
    work.rename(original)
    try:
        # Restore at the same physical path required by CMake and compiled tests.
        checkpoint.extract_checked_archive(archive, work, checksum)
        actual = inventory(work)
        assert actual == expected, 'Round-trip file bytes or paths differ'
        assert not (work / 'vcpkg/buildtrees').exists()
        assert not (work / 'vcpkg/packages').exists()
        assert (work / 'client-build/fixture space 日本語/empty-directory').is_dir()
        for name in ('desktop', 'vcpkg'):
            subprocess.run(['git', '-C', str(work / name), 'diff', '--check'], check=True)
            subprocess.run(['git', '-C', str(work / name), 'archive', '--format=tar',
                            '--output=' + str(work.parent / (name + '-fixture-source.tar')), 'HEAD'], check=True)
        report = {'classification': 'archive fixture; not an attested application build',
                  'result': 'passed', 'fileHashesCompared': len(expected),
                  'sourceBytes': sum(x.get('bytes', 0) for x in expected.values()),
                  'longestAbsolutePath': max(len(str(work / p)) for p in expected),
                  'wrongDigestRejectedBeforeWrites': True, 'samePhysicalPathRestore': True,
                  'gitSourceArchiveChecks': ['desktop', 'vcpkg'], 'creation': creation}
        (work / 'logs/checkpoint-roundtrip.json').write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps(report, indent=2), flush=True)
    finally:
        work.mkdir(exist_ok=True)
        (work / 'logs').mkdir(exist_ok=True)
        shutil.copyfile(original / 'logs/checkpoint-archive.json', work / 'logs/checkpoint-archive.json')


if __name__ == '__main__':
    main(sys.argv[1])
