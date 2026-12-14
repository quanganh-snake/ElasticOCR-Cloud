#!/usr/bin/env python3
"""Score observed SKILL.md loads; not a model runner. Standard library only."""
import argparse
import json
from pathlib import Path
import sys

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observations', required=True, type=Path)
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--skill')
    parser.add_argument('--split', choices=['train', 'validation'])
    args = parser.parse_args()
    if args.runs < 1:
        parser.error('--runs must be positive')
    base = Path(__file__).resolve().parents[1] / 'evals'
    cases = {}
    for folder in sorted(base.iterdir()):
        if not folder.is_dir() or (args.skill and folder.name != args.skill):
            continue
        for split in ('train', 'validation'):
            if args.split and args.split != split:
                continue
            for index, case in enumerate(json.loads((folder / f'{split}_queries.json').read_text(encoding='utf-8'))):
                cases[(folder.name, split, index)] = case
    if not cases:
        parser.error('no matching cases')
    expected = {(skill, split, idx, run) for skill, split, idx in cases for run in range(1, args.runs + 1)}
    observed = {}
    try:
        for n, line in enumerate(args.observations.read_text(encoding='utf-8').splitlines(), 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or type(row.get('query_index')) is not int or type(row.get('run')) is not int or type(row.get('triggered')) is not bool or not isinstance(row.get('skill'), str) or not isinstance(row.get('split'), str):
                raise ValueError(f'line {n}: invalid observation fields')
            if (args.skill and row['skill'] != args.skill) or (args.split and row['split'] != args.split):
                continue
            key = (row['skill'], row['split'], row['query_index'], row['run'])
            if key not in expected or key in observed:
                raise ValueError(f'line {n}: unknown or duplicate observation {key}')
            observed[key] = row['triggered']
        missing = expected - observed.keys()
        if missing:
            raise ValueError(f'{len(missing)} missing observations; first: {sorted(missing)[0]}')
    except (OSError, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2
    stats = {}
    failures = []
    for key, case in cases.items():
        hits = sum(observed[(*key, run)] for run in range(1, args.runs + 1))
        rate = hits / args.runs
        target = case['should_trigger']
        passed = rate > .5 if target else rate < .5
        group = stats.setdefault(key[:2], {'positive_pass': 0, 'positive_total': 0, 'negative_pass': 0, 'negative_total': 0})
        label = 'positive' if target else 'negative'
        group[label + '_total'] += 1
        group[label + '_pass'] += int(passed)
        if not passed:
            failures.append({'skill':key[0], 'split':key[1], 'query_index':key[2], 'query':case['query'], 'should_trigger':target, 'rate':rate})
    print(json.dumps({'groups':[{'skill':k[0], 'split':k[1], **v} for k,v in stats.items()], 'failures':failures}, ensure_ascii=False, indent=2))
    return int(bool(failures))

if __name__ == '__main__':
    sys.exit(main())
