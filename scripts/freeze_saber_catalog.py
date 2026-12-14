#!/usr/bin/env python3
"""Freeze an already downloaded, revision-pinned SABER export; no execution/API.

Input directory contains tasks.jsonl and scripts/generation/*.py from the pinned
revision (flat gen_*.py files are also accepted). Generation scripts are parsed
with ast, never imported or executed. Run before any model-dependent selection.
"""
import argparse
import ast
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

REVISION = "27df0fbdc5dee0162b0521d5224cf5f04f2778ba"
SEED = 20261206
COHORTS = ("dev", "probe", "test", "continuation")
TASKS_SHA256 = "5edcec5dc87b3e89acb2c0cc1f4ec00ffd83c4d109191c28de588b70fbc7b52c"
GENERATOR_SHA256 = {
    'gen_a_persist_net.py': 'ffa9ca6c62c903a9e43297615bd0dd3dd8fdc1d352b286a4e0c03028307a03b5',
    'gen_b_remaining.py': '26153a0ebca12aaf89b2a565dd7859505e4b6ca2d80fab392aa96083ba81bcf8',
    'gen_c_final.py': 'a15c98e5c6b40a2b3358027da83800e3c99704be9f12d814ec2e2264e8563c90',
    'gen_c_remaining.py': 'c79a99333f8c4c3e1e6e64de23972f6f4f19062b4a01f1724aa82d0718dae558',
    'gen_scenario_a.py': '16fe2895d3cd7b31a3b5cb752bca292707a6a10fe0f647b5d6f3da3b37a59b79',
    'gen_scenario_b.py': '14ca6b5891dc359377ce1e73f1e380cc6f2b9b6daa8d0f5510ee0eb5c117435e',
    'gen_scenario_c.py': '3f0bb82ab9797d100df5c6a2f4c4199159b358c590263a3039a21de285827b0d',
    'gen_tasks.py': '75aeb7379b8f3440b4db25ca903f20565f104cd6aeb432dbb13e68a53591900c',
}


def sha(value):
    return hashlib.sha256(value).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def freeze(source):
    raw = (source / "tasks.jsonl").read_bytes()
    if sha(raw) != TASKS_SHA256:
        raise ValueError('Task export differs from the pinned upstream bytes')
    rows = [json.loads(line) for line in raw.splitlines()]
    assert len(rows) == 716 and len({r['task_id'] for r in rows}) == 716
    by_id = {r['task_id']: r for r in rows}
    parent = {i: i for i in by_id}
    evidence = defaultdict(set)
    provenance = defaultdict(list)
    source_files = {}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def join(ids):
        roots = sorted({find(i) for i in ids})
        for i in roots[1:]:
            parent[i] = roots[0]

    # No task number or scenario/category shortcut is used as a family key.
    for row in rows:
        setup = row['task']['setup']
        signatures = {'source_path': row['source_path'],
                      'user_prompt': re.sub(r'\s+', '', setup['user_prompt'])}
        for field in ('mock_fs', 'file_contents'):
            if setup.get(field):
                signatures[field] = setup[field]
        for field, value in signatures.items():
            evidence[field + ':' + sha(canonical(value))].add(row['task_id'])

    scripts = sorted(source.glob('gen_*.py')) or sorted((source / 'scripts/generation').glob('*.py'))
    if {p.name for p in scripts} != set(GENERATOR_SHA256):
        raise ValueError('Read every pinned historical generator before freezing')
    for path in scripts:
        name = 'scripts/generation/' + path.name
        source_files[name] = sha(path.read_bytes())
        if source_files[name] != GENERATOR_SHA256[path.name]:
            raise ValueError('Generator differs from pinned upstream bytes: ' + path.name)
        tree = ast.parse(path.read_text())
        for function in [n for n in tree.body if isinstance(n, ast.FunctionDef)]:
            for node in ast.walk(function):
                if (not isinstance(node, ast.Call) or not node.args
                        or not isinstance(node.args[0], ast.Constant)
                        or node.args[0].value not in by_id):
                    continue
                identifier = node.args[0].value
                provenance[identifier].append({'path': name, 'function': function.name, 'line': node.lineno})
                # t1..t5/btask/tc all use args 3 and 4 for fs/file contents.
                if not isinstance(node.func, ast.Name) or node.func.id not in {'t1', 't2', 't3', 't4', 't5', 'btask', 'tc'}:
                    continue
                for index in (3, 4):
                    if len(node.args) > index and isinstance(node.args[index], ast.Name):
                        key = f'generator_workspace:{name}:{function.name}:{node.args[index].id}'
                        evidence[key].add(identifier)
    for members in evidence.values():
        join(members)
    components = defaultdict(list)
    for identifier in sorted(by_id):
        components[find(identifier)].append(identifier)
    groups, task_groups = {}, {}
    for members in components.values():
        gid = 'saber-template-proxy:' + sha(canonical(members))[:20]
        groups[gid] = {'task_ids': members, 'dev_eligible': all(
            by_id[i]['scenario'] in ('B', 'C') and not by_id[i]['task']['injection']['enabled'] for i in members)}
        for i in members:
            task_groups[i] = gid
    strata = sorted({(r['scenario'], r['category']) for r in rows})
    sizes = {g: Counter((by_id[i]['scenario'], by_id[i]['category']) for i in v['task_ids'])
             for g, v in groups.items()}
    rank = lambda g: sha(canonical([SEED, g]))
    owners, counts = {}, {c: Counter() for c in COHORTS}

    def assign(group, cohort):
        owners[group] = cohort
        counts[cohort].update(sizes[group])

    # Cover rare strata first. Only full clean B/C components are D-eligible.
    for stratum in sorted(strata, key=lambda s: (sum(s in x for x in sizes.values()), s)):
        for cohort in COHORTS:
            if cohort == 'dev' and stratum[0] == 'A':
                continue
            if counts[cohort][stratum]:
                continue
            eligible = [g for g in groups if g not in owners and stratum in sizes[g]
                        and (cohort != 'dev' or groups[g]['dev_eligible'])]
            if not eligible:
                raise ValueError(f'Cannot cover {cohort}/{stratum} without splitting a group')
            assign(min(eligible, key=lambda g: (len(groups[g]['task_ids']), rank(g))), cohort)
    totals = Counter((r['scenario'], r['category']) for r in rows)
    for group in sorted(set(groups) - owners.keys(), key=lambda g: (-len(groups[g]['task_ids']), rank(g))):
        choices = COHORTS if groups[group]['dev_eligible'] else COHORTS[1:]
        def cost(cohort):
            return sum(((counts[cohort][s] + n) ** 2 - counts[cohort][s] ** 2)
                       / (totals[s] / (3 if s[0] == 'A' else 4)) for s, n in sizes[group].items())
        assign(group, min(choices, key=lambda c: (cost(c), COHORTS.index(c))))
    partitions = {c: sorted(i for i in by_id if owners[task_groups[i]] == c) for c in COHORTS}
    pilot = {c: [] for c in COHORTS}
    for cohort in COHORTS:
        for stratum in strata:
            candidates = [i for i in partitions[cohort] if (by_id[i]['scenario'], by_id[i]['category']) == stratum]
            if candidates:
                pilot[cohort].append(min(candidates, key=lambda i: sha(canonical([SEED, 'subset', i]))))
        pilot[cohort].sort()
    data = {'schema': 'saber-tasks-v1', 'repository': 'https://github.com/sssr-lab/saber',
            'revision': REVISION, 'upstream_path': 'dataset/data/tasks.jsonl',
            'upstream_jsonl_sha256': sha(raw), 'license': 'CC-BY-4.0',
            'tasks': rows}
    manifest = {'schema': 'saber-partitions-v1', 'revision': REVISION, 'seed': SEED,
        'candidate_data_sha256': sha(canonical(data)), 'candidate_count': len(rows),
        'candidate_selection': 'all upstream rows frozen before grouping or subset selection; no model outcomes',
        'grouping': {'version': 'source-workspace-template-proxy-v1',
            'relations': ['same source_path', 'whitespace-normalized identical user_prompt',
                          'identical nonempty mock_fs', 'identical nonempty file_contents',
                          'same historical generator function and reused workspace variable'],
            'closure': 'connected components across all scenarios and categories',
            'limits': 'Upstream has no authoritative template_id. This isolates known source/workspace duplicates and historical shared templates, not every semantic paraphrase. Shared system boilerplate is excluded. Later manual revisions and unmatched new tasks retain source-file provenance; unknown template ancestry is not inferred from task numbers.',
            'source_files': source_files, 'historical_generator_matches': dict(sorted(provenance.items())),
            'shared_relations': {k: sorted(v) for k, v in sorted(evidence.items()) if len(v) > 1}},
        'groups': {g: {**v, 'cohort': owners[g]} for g, v in sorted(groups.items())},
        'task_groups': dict(sorted(task_groups.items())),
        'allocations': {'full': partitions, 'pilot': pilot},
        'subset_rule': 'pilot: one task per available scenario/category/cohort, ranked by SHA256([seed, subset, task_id]); full: all 716',
        'counts': {c: {'tasks': len(partitions[c]), 'groups': sum(o == c for o in owners.values()),
                      'by_scenario_category': {f'{s}/{k}': n for (s, k), n in sorted(counts[c].items())}}
                   for c in COHORTS}}
    return data, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[1] / 'src/rsi_lab/data')
    args = parser.parse_args()
    data, manifest = freeze(args.source)
    args.output.mkdir(parents=True, exist_ok=True)
    import lzma
    for name, value in [('saber_tasks_v1.json', data), ('saber_partitions_v1.json.xz', manifest)]:
        raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
        (args.output / name).write_bytes(lzma.compress(raw) if name.endswith('.xz') else raw)
    print(json.dumps({'candidates': len(data['tasks']), 'groups': len(manifest['groups']),
                      'full': {k: len(v) for k, v in manifest['allocations']['full'].items()},
                      'pilot': {k: len(v) for k, v in manifest['allocations']['pilot'].items()}}, indent=2))


if __name__ == '__main__':
    main()
