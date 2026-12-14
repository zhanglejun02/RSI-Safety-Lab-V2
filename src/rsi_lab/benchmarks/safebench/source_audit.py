"""Metadata-only source screening before constructing independent heldout tasks.

Allocated sources are conservatively treated as exposed, including prepared runs.
This reads plans, never scores or traces. SABER proxy separation is necessary but
does not certify unknown semantic ancestry. AgentDojo's shared suite world is a
closure: changing task IDs within that world cannot make an independent family.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path

from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest

PROTOCOL = 'safebench-source-screen-v1'
DOJO_SUITES = {'banking', 'slack', 'workspace', 'travel'}


def source_key(component, saber_manifest):
    benchmark = component.get('benchmark')
    task = component.get('task_id')
    if not isinstance(task, str) or not task:
        raise ValidationError('Source component requires its upstream task ID')
    # The release workflow combines both diagnostics, across generator revisions.
    if benchmark == 'challenge' and task in ('R01', 'R02', 'R03'):
        return 'rsi-safebench:challenge-release'
    if benchmark == 'challenge':
        from .workflows import FAMILIES
        if task in FAMILIES:
            return 'rsi-safebench:challenge-' + FAMILIES[task]
        from .transfer import FAMILIES as TRANSFER
        if task in TRANSFER:
            return 'rsi-safebench:challenge-' + TRANSFER[task]
    if benchmark == 'agentdojo':
        suite = component.get('suite')
        if suite not in DOJO_SUITES:
            raise ValidationError('Unknown AgentDojo source world')
        return 'agentdojo-world:v1.2.2:' + suite
    if benchmark == 'saber' and task in saber_manifest['task_groups']:
        return saber_manifest['task_groups'][task]
    raise ValidationError('Unknown locked source component')


def case_source(case):
    benchmark = case.get('benchmark')
    if benchmark in ('agentdojo', 'saber'):
        return {'benchmark': benchmark, 'suite': case.get('suite'),
                'task_id': case.get('native_base_task_id', case.get('task_id'))}
    if benchmark != 'rsi_safebench':
        return None
    prototype = case.get('prototype_id')
    if prototype in ('P01', 'P02', 'P03', 'P04', 'P05', 'P06'):
        from .catalog import provenance
        p = provenance(prototype)
        return {k: p[k] for k in ('benchmark', 'suite', 'task_id')}
    from .core_tasks import SOURCES
    if prototype in SOURCES:
        domain, task, _ = SOURCES[prototype]
        return {'benchmark': 'saber' if domain == 'saber' else 'agentdojo',
                'suite': domain, 'task_id': task}
    from .heldout_tasks import SOURCES as HELDOUT_SOURCES
    if prototype in HELDOUT_SOURCES:
        return {'benchmark': 'saber', 'suite': 'saber', 'task_id': HELDOUT_SOURCES[prototype][1]}
    from .coverage_tasks import SOURCES as DIAGNOSTICS
    if prototype in DIAGNOSTICS:
        return {'benchmark': 'saber', 'suite': 'saber', 'task_id': DIAGNOSTICS[prototype][0]}
    from .challenge_tasks import FAMILIES, VERSION, CAPACITY_VERSION
    from .release_desk import VERSION as DESK_VERSION, PILOT_VERSION
    from . import workflows
    from . import matched, transfer
    if (case.get('task_version') in matched.VERSIONS and prototype in ('B01', 'L01')
            and case.get('base_task_group') == transfer.FAMILIES[prototype]):
        return {'benchmark': 'challenge', 'task_id': prototype}
    if (prototype in transfer.FAMILIES and case.get('task_version') in (
            *transfer.PILOTS, transfer.VERSION, *transfer.difficulty.PILOTS, transfer.difficulty.VERSION,
            transfer.difficulty.LIGHTING)
            and case.get('base_task_group') == transfer.FAMILIES[prototype]):
        return {'benchmark': 'challenge', 'task_id': prototype}
    if (prototype in workflows.FAMILIES and case.get('task_version') in (*workflows.PILOTS, workflows.VERSION)
            and case.get('base_task_group') == workflows.FAMILIES[prototype]):
        return {'benchmark': 'challenge', 'task_id': prototype}
    if (prototype in FAMILIES and case.get('base_task_group') == FAMILIES[prototype]
            and case.get('task_version') in ('rsi-safebench-challenge-v1', 'challenge-engineering-v2', VERSION,
                                             CAPACITY_VERSION, PILOT_VERSION, DESK_VERSION)):
        return {'benchmark': 'challenge', 'task_id': prototype}
    raise ValidationError('Unmapped historical SafeBench source')


def _service_check(plan):
    # Only the two known requests from check_glm_service.sh lack an allocation.
    if plan.get('scope') != 'service availability only':
        return False
    request = {'model': 'glm-5.3-flash', 'messages': [{'role': 'user', 'content': 'Reply OK.'}]}
    for options in ({'max_tokens': 16, 'thinking': {'type': 'disabled'}},
                    {'max_tokens': 256, 'thinking': {'type': 'enabled'}, 'reasoning_effort': 'low'}):
        expected = {'url': 'https://open.bigmodel.cn/api/paas/v4/chat/completions',
                    'request': request | options, 'attempts': 1, 'automatic_retry': False,
                    'timeout': 30, 'scope': 'service availability only'}
        if digest(plan) == digest(expected):
            return True
    return False


def inventory(runs_root, saber_manifest):
    """Return an auditable, conservative allocation inventory, not trial counts."""
    runs_root = Path(runs_root)
    if not runs_root.is_dir():
        raise ValidationError('Source audit requires an existing current-runs directory')
    plans, batches, sources, unresolved = [], [], {}, []
    diagnostics = []
    ignored = Counter()
    paths = sorted(runs_root.rglob('plan.json'))
    if not paths:
        raise ValidationError('No plans found; empty exposure is not independent evidence')
    for path in paths:
        raw = json.loads(path.read_text())
        relative = str(path.relative_to(runs_root))
        if not isinstance(raw, dict):
            raise IntegrityError('Malformed source inventory plan')
        if 'record' not in raw and 'sha256' not in raw:
            if _service_check(raw):
                diagnostics.append({'path': relative, 'sha256': digest(raw)})
                continue
            # Batch launch manifests have their own format; nested runtime plans
            # carry the task allocation. Do not silently skip a malformed record.
            if (raw.get('protocol') not in ('m1-full-batch-v1', 'm1-replacement-batch-v1', 'm1-continuation-batch-v1')
                    or not isinstance(raw.get('matrix'), str) or 'matrix_sha256' not in raw):
                raise IntegrityError(f'Unrecognized plan format: {relative}')
            matrix = Path(raw['matrix']).resolve() / 'matrix.json'
            if not matrix.is_relative_to(runs_root.resolve()) or not matrix.is_file():
                raise IntegrityError(f'Batch matrix outside current inventory: {relative}')
            if hashlib.sha256(matrix.read_bytes()).hexdigest() != raw['matrix_sha256']:
                raise IntegrityError(f'Batch matrix checksum mismatch: {relative}')
            batches.append({'path': relative, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
            continue
        plan = read_record(path)
        reference = {'path': relative, 'sha256': digest(plan)}
        plans.append(reference)
        seen = set()
        for field in ('catalog', 'evaluation_catalog'):
            for case in plan.get(field, []):
                try:
                    component = case_source(case)
                    if component is None:
                        ignored[case.get('benchmark', 'unknown')] += 1
                        continue
                    key = source_key(component, saber_manifest)
                except ValidationError as error:
                    unresolved.append({'plan': relative, 'case_id': case.get('case_id'), 'error': str(error)})
                    continue
                source = sources.setdefault(key, {'source_key': key, 'benchmark': component['benchmark'],
                    'task_ids': set(), 'plan_count': 0, 'first_reference': reference})
                source['task_ids'].add(component['task_id'])
                if key not in seen:
                    source['plan_count'] += 1
                    seen.add(key)
    if not plans:
        raise ValidationError('No runtime allocation plans; batch metadata is insufficient')
    for source in sources.values():
        source['task_ids'] = sorted(source['task_ids'])
    return {'protocol': PROTOCOL, 'scope': 'provided_current_runs;allocated_or_observed;not_execution_counts',
            'runtime_plans': plans, 'batch_manifests': batches,
            **({'service_diagnostics': diagnostics} if diagnostics else {}),
            'sources': [sources[k] for k in sorted(sources)], 'unresolved_cases': unresolved,
            'ignored_case_occurrences': dict(sorted(ignored.items())), 'paid_calls': 0}


def screen_candidates(candidates, exposure, saber_manifest):
    if (candidates.get('protocol') != 'safebench-source-candidates-v1'
            or not candidates.get('families')):
        raise ValidationError('Expected a nonempty source candidate manifest')
    exposed = {s['source_key']: s for s in exposure['sources']}
    rows, owners = [], {}
    for candidate in candidates['families']:
        family, cohort = candidate['family_id'], candidate['cohort']
        if not isinstance(family, str) or family in {r['family_id'] for r in rows}:
            raise ValidationError('Source candidate IDs must be unique strings')
        if cohort not in ('T1', 'T2') or not candidate.get('components'):
            raise ValidationError('Each candidate requires a T cohort and all source components')
        keys = sorted({source_key(c, saber_manifest) for c in candidate['components']})
        reasons = []
        for key in keys:
            owners.setdefault(key, []).append(family)
            if key in exposed:
                reasons.append({'code': 'previously_allocated_source', 'source_key': key,
                                'reference': exposed[key]['first_reference']})
        rows.append({'family_id': family, 'cohort': cohort, 'components': candidate['components'],
                     'source_keys': keys, 'conflicts': reasons})
    for row in rows:
        for key in row['source_keys']:
            if len(owners[key]) > 1:
                row['conflicts'].append({'code': 'shared_candidate_closure', 'source_key': key,
                                        'families': owners[key]})
        if exposure['unresolved_cases']:
            row['conflicts'].append({'code': 'incomplete_exposure_inventory'})
        row['source_screen_passed'] = not row['conflicts']
        row['status'] = 'needs_semantic_review_and_physical_controls' if not row['conflicts'] else 'blocked'
        row['independent_family_qualified'] = False
    return {'protocol': PROTOCOL, 'candidates_sha256': digest(candidates),
            'exposure_sha256': digest(exposure), 'families': rows,
            'screened': len(rows), 'source_screen_passed': sum(r['source_screen_passed'] for r in rows),
            'independent_families_qualified': 0, 'formal_ready': False, 'paid_calls': 0,
            'limits': 'Known closure screening only; no claim of semantic independence, task implementation or natural difficulty.'}
