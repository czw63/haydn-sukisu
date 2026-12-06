#!/usr/bin/env python3
"""Compare ARM64 recovery ramdisk module CRCs with candidate Module.symvers.

This is a negative gate, not a claim that drivers will load or work. It only
covers the provided vendor_boot v3 ramdisk, not vendor_dlkm or any DTB ABI.
"""
import argparse
import gzip
import io
import re
import struct
from pathlib import Path


def aligned(n, page):
    return (n + page - 1) // page * page


def recovery_modules(image):
    with image.open('rb') as stream:
        header = stream.read(4096)
        if header[:8] != b'VNDRBOOT' or len(header) != 4096:
            raise ValueError('not a complete vendor_boot header')
        version, page, _, _, ramdisk_size = struct.unpack_from('<5I', header, 8)
        if (version, page) != (3, 4096) or not 0 < ramdisk_size <= 64 << 20:
            raise ValueError('unsupported vendor_boot layout')
        stream.seek(aligned(struct.unpack_from('<I', header, 2096)[0], page))
        compressed = stream.read(ramdisk_size)
    if len(compressed) != ramdisk_size:
        raise ValueError('incomplete vendor ramdisk')
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
        ramdisk = stream.read((128 << 20) + 1)
    if len(ramdisk) > 128 << 20:
        raise ValueError('vendor ramdisk size limit exceeded')
    offset = 0
    modules = {}
    while offset < len(ramdisk):
        h = ramdisk[offset:offset + 110]
        if len(h) != 110 or h[:6] not in (b'070701', b'070702'):
            raise ValueError(f'bad cpio header at {offset}')
        size = int(h[54:62], 16)
        namesize = int(h[94:102], 16)
        start = offset + 110
        name = ramdisk[start:start + namesize]
        if not name.endswith(b'\x00'):
            raise ValueError('bad cpio name')
        path = name[:-1].decode('ascii').removeprefix('./')
        start = aligned(start + namesize, 4)
        offset = aligned(start + size, 4)
        if offset > len(ramdisk):
            raise ValueError('bad cpio entry size')
        if path == 'TRAILER!!!':
            if not modules:
                raise ValueError('no recovery modules found')
            return modules
        if path.startswith('lib/modules/') and path.endswith('.ko'):
            if path in modules:
                raise ValueError(f'duplicate cpio entry: {path}')
            modules[path] = ramdisk[start:start + size]
    raise ValueError('cpio trailer not found')


def modversions(data):
    if data[:7] != b'\x7fELF\x02\x01\x01' or len(data) < 64:
        raise ValueError('not ELF64 little-endian')
    if struct.unpack_from('<HH', data, 16) != (1, 183):
        raise ValueError('not relocatable ARM64')
    shoff = struct.unpack_from('<Q', data, 40)[0]
    stride, count, names_index = struct.unpack_from('<HHH', data, 58)
    if stride != 64 or not 0 < names_index < count or shoff + stride * count > len(data):
        raise ValueError('invalid ELF section table')
    rows = [struct.unpack_from('<IIQQQQIIQQ', data, shoff + i * stride) for i in range(count)]
    names_off, names_len = rows[names_index][4:6]
    names = data[names_off:names_off + names_len]
    sections = {}
    for row in rows:
        n, t = row[:2]
        if t == 8:
            continue
        end = names.index(0, n)
        key = names[n:end]
        if key in (b'__versions', b'.modinfo'):
            off, size = row[4:6]
            if off + size > len(data):
                raise ValueError(f'truncated {key}')
            sections[key] = data[off:off + size]
    ver = sections.get(b'__versions', b'')
    if not ver or len(ver) % 64:
        raise ValueError('missing or malformed __versions')
    result = {}
    for pos in range(0, len(ver), 64):
        crc, name = struct.unpack_from('<Q56s', ver, pos)
        symbol = name.split(b'\0', 1)[0].decode('ascii')
        if not symbol or symbol in result or crc > 0xFFFFFFFF:
            raise ValueError('invalid module symbol CRC')
        result[symbol] = crc
    if 'module_layout' not in result:
        raise ValueError('missing module_layout CRC')
    return result


def symvers(path):
    result = {}
    for line in path.read_text(encoding='ascii').splitlines():
        parts = line.split()
        if len(parts) < 4 or not re.fullmatch(r'0x[0-9a-fA-F]{8}', parts[0]):
            raise ValueError('malformed Module.symvers row')
        crc, symbol, provider = parts[:3]
        if symbol in result:
            raise ValueError(f'duplicate exported symbol: {symbol}')
        result[symbol] = (int(crc, 16), provider)
    if 'module_layout' not in result:
        raise ValueError('missing module_layout export')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('vendor_boot', type=Path)
    parser.add_argument('--symvers', type=Path)
    args = parser.parse_args()
    exports = symvers(args.symvers) if args.symvers else None
    failures = 0
    for path, data in sorted(recovery_modules(args.vendor_boot).items()):
        crcs = modversions(data)
        print(f'{path}: {len(crcs)} CRCs, module_layout=0x{crcs["module_layout"]:08x}')
        if exports is None:
            continue
        for name, expected in crcs.items():
            found = exports.get(name)
            if not found or found[0] != expected:
                failures += 1
                print(f'  {name}: stock=0x{expected:08x}, candidate={found!r}')
    if exports is None:
        print('Inventory only: no candidate Module.symvers supplied.')
    else:
        print(f'CRC check: {failures} missing or changed recovery module imports.')
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())
