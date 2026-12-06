#!/usr/bin/env python3
"""Compare a v3 boot candidate's payloads without writing to the device."""

import argparse
import hashlib
import os
import struct
from pathlib import Path

PAGE = 4096


def align(size):
    return (size + PAGE - 1) & ~(PAGE - 1)


def read_v3(path):
    with path.open('rb') as file:
        header = file.read(PAGE)
        if len(header) != PAGE or header[:8] != b'ANDROID!':
            raise ValueError(f'{path}: bad boot magic or truncated header')
        kernel_size, ramdisk_size, _, header_size = struct.unpack_from('<4I', header, 8)
        version, = struct.unpack_from('<I', header, 40)
        if version != 3 or header_size != 1580 or not kernel_size or not ramdisk_size:
            raise ValueError(f'{path}: expected v3 with nonempty kernel and ramdisk')
        if PAGE + align(kernel_size) + align(ramdisk_size) > os.fstat(file.fileno()).st_size:
            raise ValueError(f'{path}: truncated payload')
        kernel = file.read(kernel_size)
        file.seek(PAGE + align(kernel_size))
        ramdisk = file.read(ramdisk_size)
        if len(kernel) != kernel_size or len(ramdisk) != ramdisk_size:
            raise ValueError(f'{path}: incomplete payload read')
    return header, kernel, ramdisk


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('baseline', type=Path)
    parser.add_argument('image', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    original, _, stock_ramdisk = read_v3(args.baseline)
    new, kernel, ramdisk = read_v3(args.candidate)
    if original[16:1580] != new[16:1580]:
        raise ValueError('boot header changed beyond kernel and ramdisk sizes')
    expected = args.image.read_bytes()
    if expected[0x38:0x3c] != b'ARM\x64' or kernel != expected:
        raise ValueError('candidate does not contain the exact raw ARM64 Image')
    if ramdisk != stock_ramdisk:
        raise ValueError('candidate ramdisk differs from the stock compressed bytes')
    print(f'raw ARM64 Image: {len(kernel)} bytes, SHA-256 {hashlib.sha256(kernel).hexdigest()}')
    print(f'stock ramdisk: {len(ramdisk)} bytes, SHA-256 {hashlib.sha256(ramdisk).hexdigest()}')
    print('boot header preserved except kernel and ramdisk size fields; no AVB validity claim')


if __name__ == '__main__':
    main()
