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

    def arm64_exceptions(self):
        """Inspect documented ARM64 .pdata/.xdata and MSVC import thunks.

        https://learn.microsoft.com/cpp/build/arm64-exception-handling
        Count function records (including fragments), not unique handlers.
        This is structural evidence; the native RAII probe checks behavior.
        """
        if self.machine != ARM64:
            return None
        result = {'functionRecords': 0, 'languageHandlerRecords': 0, 'cxxHandlerRecords': 0}
        if self.directories <= 3:
            return result
        # Import address table slots -> imported symbol, without loading a DLL.
        slots = {}
        if self.directories > 1:
            rva, size = struct.unpack('<II', self.take(self.optional + 120, 8))
            if size > 1024 * 1024:
                raise ValueError('Oversized import directory')
            for pos in range(0, size - 19, 20) if rva else ():
                descriptor = struct.unpack('<IIIII', self.take(self.offset(rva + pos, 20), 20))
                if not any(descriptor):
                    break
                lookup, _, _, _, iat = descriptor
                for index in range(65536):
                    entry = self.number(self.offset((lookup or iat) + index * 8, 8), '<Q')
                    if not entry:
                        break
                    if entry >> 63:
                        continue
                    offset = self.offset(entry + 2)
                    end = self.data.find(b'\0', offset, offset + 512)
                    if end < 0:
                        raise ValueError('Unterminated import symbol')
                    slots[iat + index * 8] = self.data[offset:end].decode('ascii')
                else:
                    raise ValueError('Oversized import thunk table')

        def handler_symbol(rva):
            # MSVC ARM64 import thunk: ADRP Xn, page; LDR Xn,[Xn,#imm]; BR Xn.
            a, b, c = struct.unpack('<III', self.take(self.offset(rva, 12), 12))
            register = a & 31
            if (a & 0x9F000000 == 0x90000000 and b & 0xFFC00000 == 0xF9400000
                    and b & 31 == register and (b >> 5) & 31 == register
                    and c == 0xD61F0000 | (register << 5)):
                immediate = ((a >> 29) & 3) | (((a >> 5) & 0x7FFFF) << 2)
                if immediate & (1 << 20):
                    immediate -= 1 << 21
                slot = (rva & ~4095) + (immediate << 12) + (((b >> 10) & 4095) * 8)
                return slots.get(slot)
            return None

        rva, size = struct.unpack('<II', self.take(self.optional + 112 + 3 * 8, 8))
        if not rva:
            return result
        if size % 8 or size > 32 * 1024**2:
            raise ValueError('Invalid ARM64 exception directory length')
        for pos in range(0, size, 8):
            start, unwind = struct.unpack('<II', self.take(self.offset(rva + pos, 8), 8))
            self.offset(start, 4)
            result['functionRecords'] += 1
            if unwind & 3:  # Packed unwind / link records have no own handler.
                continue
            offset = self.offset(unwind, 4)
            header = self.number(offset, '<I')
            if (header >> 18) & 3:
                raise ValueError('Unsupported ARM64 unwind version')
            epilogs, words = (header >> 22) & 31, header >> 27
            header_bytes = 4
            if not epilogs and not words:
                extension = self.number(self.offset(unwind + 4, 4), '<I')
                epilogs, words = extension & 65535, (extension >> 16) & 255
                header_bytes = 8
            handler_offset = header_bytes + (0 if header & (1 << 21) else epilogs * 4) + words * 4
            self.offset(unwind, handler_offset)
            if header & (1 << 20):
                handler = self.number(self.offset(unwind + handler_offset, 4), '<I')
                result['languageHandlerRecords'] += 1
                symbol = handler_symbol(handler)
                if symbol in ('__CxxFrameHandler3', '__CxxFrameHandler4'):
                    result['cxxHandlerRecords'] += 1
        return result

    def cfg_metadata(self):
        # IMAGE_LOAD_CONFIG_DIRECTORY64, GuardFlags offset 144; use both the
        # directory and structure sizes so older, shorter records fail safely.
        if self.directories <= 10:
            return None
        rva, size = struct.unpack('<II', self.take(self.optional + 112 + 10 * 8, 8))
        if not rva or size < 148:
            return None
        offset = self.offset(rva, 148)
        if self.number(offset, '<I') < 148:
            return None
        guard_flags = self.number(offset + 144, '<I')
        return {'guardFlags': f'{guard_flags:08x}', 'instrumented': bool(guard_flags & 0x100),
                'functionTablePresent': bool(guard_flags & 0x400),
                'functionCount': self.number(offset + 136, '<Q'),
                'checkPointerPresent': bool(self.number(offset + 112, '<Q'))}


def audit(root, system_dir=None, arm64x=(), require_mitigations=False, require_cxx_unwind=()):
    root = pathlib.Path(root)
    paths = sorted(p for p in root.rglob('*') if p.is_file() and p.suffix.lower() in ('.exe', '.dll', '.drv', '.pyd'))
    if not paths:
        raise ValueError('No PE files found')
    allowed = {x.lower() for x in arm64x}
    files = []
    required_unwind = {name.lower() for name in require_cxx_unwind}
    for path in paths:
        data = path.read_bytes()
        pe = PE(data)
        if pe.machine != ARM64 and not (pe.machine == ARM64X and path.name.lower() in allowed):
            raise ValueError(f'Architecture mismatch {path}: 0x{pe.machine:04x}')
        imports = pe.imports()
        exceptions = pe.arm64_exceptions()
        cfg_metadata = pe.cfg_metadata()
        if path.name.lower() in required_unwind:
            if not exceptions or not exceptions['cxxHandlerRecords']:
                raise ValueError(f'Missing C++ exception handler metadata: {path}')
            if not cfg_metadata or not cfg_metadata['instrumented'] or not cfg_metadata['checkPointerPresent']:
                raise ValueError(f'Missing CFG instrumentation metadata: {path}')
            required_unwind.remove(path.name.lower())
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
                      'sha256': digest, 'imports': imports, 'mitigations': mitigations,
                      'exceptions': exceptions, 'cfgMetadata': cfg_metadata})
    if required_unwind:
        raise ValueError('Missing C++ unwind audit images: ' + ', '.join(sorted(required_unwind)))
    return files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root')
    parser.add_argument('--system-dir')
    parser.add_argument('--allow-arm64x', action='append', default=[])
    parser.add_argument('--require-mitigations', action='store_true')
    parser.add_argument('--require-cxx-unwind', action='append', default=[])
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = audit(args.root, args.system_dir, args.allow_arm64x, args.require_mitigations, args.require_cxx_unwind)
    pathlib.Path(args.output).write_text(json.dumps(result, indent=2) + '\n')
    print(f'Architecture/import audit: {len(result)} PE images')


if __name__ == '__main__':
    main()
