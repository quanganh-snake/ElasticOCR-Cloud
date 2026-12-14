#!/usr/bin/env python3
"""Read only first physical lines of project lessons; never mutate files."""
import argparse
import re
import sys
from pathlib import Path

def scan(root):
    root = root.resolve(strict=True)
    if not (root / 'AGENTS.md').is_file() or not (root / '.agents/context/memory-protocol.md').is_file():
        raise ValueError('Not the ElasticOCR Cloud repo root')
    directory = root / 'memory'
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError('Expected a real repo-local memory directory')
    rows, errors = [], []
    for path in sorted(directory.iterdir()):
        if path.name == '.gitkeep' and not path.is_symlink() and path.is_file():
            continue
        if path.is_symlink() or not path.is_file() or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*\.md', path.name):
            errors.append(f'{path.name}: invalid entry (expected plain kebab-case .md file)')
            continue
        try:
            # Binary bounded read: only the first physical line is decoded.
            with path.open('rb') as handle:
                raw = handle.readline(8193)
            if len(raw) > 8192:
                raise ValueError('first line exceeds 8192 bytes')
            summary = raw.decode('utf-8').rstrip('\r\n').strip()
            if not summary or summary == '---' or summary.startswith('<'):
                raise ValueError('missing actionable first-line summary')
            rows.append((path.name, summary))
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(f'{path.name}: {exc}')
    return rows, errors

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--check', action='store_true', help='Suppress summaries; return nonzero for invalid entries')
    args = parser.parse_args()
    try:
        rows, errors = scan(args.root)
    except (OSError, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    if not args.check:
        for name, summary in rows:
            print(f'{name} | {summary}')
    for error in errors:
        print(f'ERROR: {error}', file=sys.stderr)
    print(f'Lessons: {len(rows)}; invalid entries: {len(errors)}')
    if not rows and not errors:
        print('No stored lessons yet.')
    return int(bool(errors))

if __name__ == '__main__':
    sys.exit(main())
