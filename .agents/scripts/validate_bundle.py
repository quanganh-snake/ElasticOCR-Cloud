#!/usr/bin/env python3
"""Structural checks for this bundle (not official skills-ref, no activation test)."""
import json
import re
import sys
from pathlib import Path
try:
    import yaml
except ImportError:
    sys.exit('Install PyYAML in a venv: python -m pip install PyYAML')

def main():
    root = Path(__file__).resolve().parents[2]
    errors = []
    def check(condition, message):
        if not condition:
            errors.append(message)
    for item in ('AGENTS.md', 'README.md', 'memory', '.agents/context/project-brief.md', '.agents/context/memory-protocol.md'):
        check((root/item).exists(), f'missing {item}')
    skills = sorted((root/'.agents/skills').glob('*/SKILL.md'))
    check(len(skills) == 9, f'expected 9 skills, found {len(skills)}')
    total = 0
    for p in skills:
        n = p.parent.name
        raw = p.read_text(encoding='utf-8')
        match = re.fullmatch(r'---\n(.*?)\n---\n(.*)', raw, re.S)
        if not match:
            errors.append(f'{n}: invalid frontmatter delimiters'); continue
        try:
            meta = yaml.safe_load(match[1])
        except yaml.YAMLError as exc:
            errors.append(f'{n}: {exc}'); continue
        if not isinstance(meta, dict):
            errors.append(f'{n}: invalid metadata'); continue
        name, desc = meta.get('name'), meta.get('description')
        check(name == n and bool(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', n)) and len(n)<=64, f'{n}: invalid name')
        check(isinstance(desc,str) and 1<=len(desc)<=1024 and desc.startswith('Use this skill when'), f'{n}: invalid description')
        check(bool(match[2].strip()) and len(raw.splitlines())<500, f'{n}: body missing or too long')
        for target in re.findall(r'\]\(((?:references|assets|scripts)/[^)]+)\)',match[2]):
            check((p.parent/target).is_file(),f'{n}: missing link {target}')
        check((p.parent/'references/runbook.md').is_file(), f'{n}: missing runbook')
        seen=set()
        for split, size in [('train',12),('validation',8)]:
            try:
                queries=json.loads((root/f'.agents/evals/{n}/{split}_queries.json').read_text(encoding='utf-8'))
                check(isinstance(queries,list) and len(queries)==size, f'{n}/{split}: count')
                check(sum(q['should_trigger'] is True for q in queries)==size//2, f'{n}/{split}: balance')
                for q in queries:
                    check(type(q['should_trigger']) is bool and isinstance(q['query'],str) and bool(q['query'].strip()),f'{n}/{split}: invalid case')
                    check(q['query'] not in seen, f'{n}: duplicate or leaked query')
                    seen.add(q['query'])
                total+=len(queries)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                errors.append(f'{n}/{split}: {exc}')
        print(f'{n}: {len(desc) if isinstance(desc,str) else 0} description chars; {len(raw.splitlines())} lines')
    for error in errors:
        print('ERROR:',error,file=sys.stderr)
    print(f'{len(skills)} skills, {total} labeled queries, {len(errors)} errors')
    return int(bool(errors))

if __name__ == '__main__':
    sys.exit(main())
