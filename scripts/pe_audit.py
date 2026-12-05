#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Bounded PE32+ machine and normal/delay import inspection; no PE execution."""
import argparse
import hashlib
import json
import pathlib
import struct

ARM64 = 0xAA64
ARM64X = 0xA64E


class PE:
    def __init__(self, data):
        self.data = data
        if self.take(0, 2) != b'MZ':
            raise ValueError('Missing DOS header')
        pe = self.number(0x3C, '<I')
        if self.take(pe, 4) != b'PE\0\0':
            raise ValueError('Missing PE header')
        self.machine = self.number(pe + 4, '<H')
        count = self.number(pe + 6, '<H')
        size = self.number(pe + 20, '<H')
        self.optional = pe + 24
        if size < 112 or self.number(self.optional, '<H') != 0x20B:
            raise ValueError('Expected PE32+ optional header')
        self.take(self.optional, size)
        self.image_base = self.number(self.optional + 24, '<Q')
        self.entry_point = self.number(self.optional + 16, '<I')
        self.dll_characteristics = self.number(self.optional + 70, '<H')
        self.directories = min(self.number(self.optional + 108, '<I'), (size - 112) // 8)
        self.headers_size = self.number(self.optional + 60, '<I')
        self.sections = []
        self.section_characteristics = []
        if count > 96:
            raise ValueError('Too many sections')
        for i in range(count):
            section = self.optional + size + i * 40
            self.take(section, 40)
            virtual_size, rva, raw_size, raw = struct.unpack_from('<IIII', data, section + 8)
            self.take(raw, raw_size)
            self.sections.append((rva, virtual_size, raw_size, raw))
            self.section_characteristics.append(self.number(section + 36, '<I'))

    def cfg_applicable(self, imports):
        # Resource/data-only DLLs (notably ICU's icudt) contain no calls for CFG
        # to instrument. Prove that structurally; never exempt by filename.
        active_directories = any(self.directories > index and self.number(self.optional + 112 + index * 8, '<I')
                                 for index in (9, 14))  # TLS callbacks / CLR
        return bool(self.entry_point or imports or active_directories
                    or any(flags & (0x20000000 | 0x20) for flags in self.section_characteristics))

    def take(self, offset, size):
        if offset < 0 or size < 0 or offset + size > len(self.data):
            raise ValueError('PE offset outside file')
        return self.data[offset:offset + size]

    def number(self, offset, fmt):
        return struct.unpack(fmt, self.take(offset, struct.calcsize(fmt)))[0]

    def offset(self, rva, size=1):
        if rva < self.headers_size:
            self.take(rva, size)
            return rva
        for start, _, raw_size, raw in self.sections:
            if start <= rva and rva + size <= start + raw_size:
                return raw + rva - start
        raise ValueError('RVA has no file-backed bytes')

    def name(self, rva):
        offset = self.offset(rva)
        end = self.data.find(b'\0', offset, offset + 512)
        if end < 0:
            raise ValueError('Unterminated DLL name')
        name = self.data[offset:end].decode('ascii').lower()
        if not name or any(x in name for x in '/\\:') or not name.endswith(('.dll', '.drv')):
            raise ValueError('Invalid import name')
        return name

    def imports(self):
        names = set()
        for index, entry_size, name_offset in [(1, 20, 12), (13, 32, 4)]:
            if self.directories <= index:
                continue
            rva, size = struct.unpack('<II', self.take(self.optional + 112 + index * 8, 8))
            if not rva:
                continue
            if size < entry_size or size > 1024 * 1024:
                raise ValueError('Invalid import directory length')
            terminated = False
            for pos in range(0, size - entry_size + 1, entry_size):
                descriptor = self.take(self.offset(rva + pos, entry_size), entry_size)
                if not any(descriptor):
                    terminated = True
                    break
                name_rva = struct.unpack_from('<I', descriptor, name_offset)[0]
                if index == 13 and not (struct.unpack_from('<I', descriptor)[0] & 1):
                    name_rva -= self.image_base
                names.add(self.name(name_rva))
            if not terminated:
                raise ValueError('Unterminated import directory')
        return sorted(names)


def audit(root, system_dir=None, arm64x=(), require_mitigations=False):
    root = pathlib.Path(root)
    paths = sorted(p for p in root.rglob('*') if p.is_file() and p.suffix.lower() in ('.exe', '.dll', '.drv', '.pyd'))
    if not paths:
        raise ValueError('No PE files found')
    allowed = {x.lower() for x in arm64x}
    files = []
    for path in paths:
        data = path.read_bytes()
        pe = PE(data)
        if pe.machine != ARM64 and not (pe.machine == ARM64X and path.name.lower() in allowed):
            raise ValueError(f'Architecture mismatch {path}: 0x{pe.machine:04x}')
        imports = pe.imports()
        digest = hashlib.sha256(data).hexdigest()
        mitigations = {'aslr': bool(pe.dll_characteristics & 0x40),
                       'highEntropyAslr': bool(pe.dll_characteristics & 0x20),
                       'dep': bool(pe.dll_characteristics & 0x100),
                       'cfg': bool(pe.dll_characteristics & 0x4000),
                       'cfgApplicable': pe.cfg_applicable(imports)}
        if require_mitigations:
            if not all(mitigations[x] for x in ('aslr', 'highEntropyAslr', 'dep')):
                raise ValueError(f'Missing ASLR/DEP mitigation: {path}')
            if mitigations['cfgApplicable'] and not mitigations['cfg']:
                raise ValueError(f'Missing Control Flow Guard: {path}')
        if system_dir:
            for name in imports:
                # App-local DLLs are resolved beside the importer or main EXE.
                # Windows API-set contracts are resolved by the operating system.
                if name.startswith(('api-ms-win-', 'ext-ms-win-')):
                    continue
                if not any((directory / name).is_file() for directory in (path.parent, root, pathlib.Path(system_dir))):
                    raise ValueError(f'Missing import for {path}: {name}')
        files.append({'path': path.relative_to(root).as_posix(), 'machine': f'{pe.machine:04x}',
                      'sha256': digest, 'imports': imports, 'mitigations': mitigations})
    return files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root')
    parser.add_argument('--system-dir')
    parser.add_argument('--allow-arm64x', action='append', default=[])
    parser.add_argument('--require-mitigations', action='store_true')
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = audit(args.root, args.system_dir, args.allow_arm64x, args.require_mitigations)
    pathlib.Path(args.output).write_text(json.dumps(result, indent=2) + '\n')
    print(f'Architecture/import audit: {len(result)} PE images')


if __name__ == '__main__':
    main()
