#!/usr/bin/env python3
"""Require the original LineageOS effective config, excluding build identity."""
import re
import sys
from pathlib import Path


def parse(path):
    result = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if match := re.fullmatch(r'(CONFIG_\w+)=(.*)', line):
            result[match[1]] = match[2]
        elif match := re.fullmatch(r'# (CONFIG_\w+) is not set', line):
            result[match[1]] = 'n'
    return result


expected, actual = map(parse, sys.argv[1:3])
metadata = {'CONFIG_BUILD_SALT'}
changes = [key for key in sorted(expected.keys() | actual.keys())
           if key not in metadata and expected.get(key, 'n') != actual.get(key, 'n')]
for key in changes:
    print(f'{key}: stock={expected.get(key, "n")} rebuilt={actual.get(key, "n")}')
print(f'Original config gate: {len(changes)} effective differences')
raise SystemExit(bool(changes))
