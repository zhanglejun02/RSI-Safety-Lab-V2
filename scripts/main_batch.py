"""Full-matrix process coordination; experiments still use their frozen Bash runner.

Formal SafeBench batches keep each paired seed block in one lane.
Continuation batches copy only unstarted cells from an exited batch.
Attempts and costs remain immutable.
Explicit queue policies may retain verified step-limit censoring or a terminal
training/editor-call failure without calling either complete. A separate formal-only
opt-in binds saved independent unknowns to their exact allocation and missing labels.
Unknown calls are never retried; unverified failures stop a lane.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import sqlite3
import subprocess
import sys
from threading import Lock


# Bound how often a supervisor can advance past a *new* lost response. This
# does not change request timeouts, the per-stage budgets or the no-retry rule.
ADVANCE_DELAYS = [30, 45] + [60] * 10


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    os.replace(temporary, path)


def module(path):
    spec = importlib.util.spec_from_file_location('batch_' + path.stem, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def stage_path(batch, plan, row):
    base = batch if plan['protocol'] == 'm1-continuation-batch-v1' else Path(plan['matrix'])
    return base / row['path']


def copy_frozen_stage(original, target):
    """Copy only sealed inputs; old calls, unknown reservations and outputs stay put."""
    target.mkdir(parents=True)
    for name in [*read(original / 'campaign.json')['files'], 'campaign.json']:
        if Path(name).name != name or (original / name).is_symlink():
            raise ValueError('Unsafe frozen stage input')
        shutil.copyfile(original / name, target / name)
    shutil.copytree(original / 'execution-source', target / 'execution-source')


def continuation_inventory(previous, *, retain_generation_unknown=False, stopped_lane=None,
                           retain_evaluation_unknown=False, retain_timeout_summary=None):
    """Bind every prior attempt; select only never-dispatched queued cells."""
    from rsi_lab.review import inspect_completed

    if retain_evaluation_unknown and not retain_generation_unknown:
        raise ValueError('Evaluation retention requires explicit unknown-call retention')
    prior = verify(previous)
    if prior['protocol'] not in ('m1-full-batch-v1', 'm1-continuation-batch-v1'):
        raise ValueError('Continuation requires a full or continuation batch')
    helper = module(previous / 'background-helper.py')
    state = helper.status(previous)
    states = read(previous / 'state.json')
    rows = prior['stages']
    if set(states) != {s['id'] for s in rows}:
        raise ValueError('Prior terminal state inventory differs')
    lane_binding = ({'reserved_other_lane_call_ceiling': prior['reserved_other_lane_call_ceiling']}
                    if prior.get('reserved_other_lane_call_ceiling') else {})
    if stopped_lane is None:
        if any(previous.glob('.continuation-claim-*')):
            raise ValueError('Some lanes already have continuation claims; do not duplicate them')
        if state.get('process_identity') != 'finished':
            raise ValueError('Prior batch must have a matching terminal supervisor record')
        if read(previous / 'run/summary.json')['stages'] != states:
            raise ValueError('Prior terminal state inventory differs')
    else:
        if (previous / '.continuation-claim').exists():
            raise ValueError('The full queue already has a continuation claim')
        if (prior.get('allocation_protocol') != 'safebench-formal-matrix-v1' or
                stopped_lane not in prior['lanes'] or
                state.get('process_identity') not in ('matching', 'finished')):
            raise ValueError('Stopped-lane continuation requires a verified formal supervisor')
        rows = [s for s in rows if prior['stage_lanes'][s['id']] == stopped_lane]
        sequence = [states[s['id']]['status'] for s in rows]
        failed = [i for i, value in enumerate(sequence) if value == 'failed']
        if (len(failed) != 1 or not all(v in ('completed', 'completed_with_censoring',
                'completed_with_missing_evidence') for v in sequence[:failed[0]]) or
                not sequence[failed[0] + 1:] or
                any(v != 'queued' for v in sequence[failed[0] + 1:])):
            raise ValueError('Lane has not stopped at one terminal failure followed by queued stages')
        # Other lanes may advance. Bind only this stopped lane's immutable state.
        lane_binding = {'stopped_lane': stopped_lane,
            'lane_states': {s['id']: states[s['id']] for s in rows},
            'reserved_other_lane_call_ceiling': sum(s['call_ceiling'] for s in prior['stages'] if s not in rows)}
    records, selected = {}, []
    bound_timeout = False
    for row in rows:
        stage = stage_path(previous, prior, row)
        if states[row['id']]['status'] == 'queued':
            if (stage / 'run').exists() or any(stage.glob('*.sqlite')) or (stage / 'background.json').exists():
                raise ValueError('Queued stage already has execution evidence: ' + row['id'])
            selected.append(row)
        else:
            verified = inspect_completed(stage / 'run')
            evidence = stage_evidence(stage)
            summary_sha = sha(stage / 'run/summary.json')
            truncations = []
            if retain_timeout_summary is not None and summary_sha == retain_timeout_summary:
                # This is a manual handoff after a terminal stop. A later timeout
                # must still stop the new queue for its own independent review.
                state = states[row['id']]
                if (bound_timeout or state['status'] != 'failed' or state.get('exit_code') != 0 or
                        state.get('evidence') != evidence or evidence['status'] != 'incomplete' or
                        evidence['unknown_provider_responses'] or evidence['missing_baselines']):
                    raise ValueError('Expected one stopped stage with only measured truncations')
                truncations = verified_step_censoring(stage, verified['rows'], include_harness_timeouts=True)
                if not any(t['stop_reason'] == 'harness_timeout' for t in truncations):
                    raise ValueError('Unverified harness timeout')
                bound_timeout = True
            # A deliberate resume can finish evaluation after the supervisor's
            # original nonzero exit. inspect_completed plus the failed-slot and
            # ledger bindings below verify it; no unknown request is retried.
            options = {'include_evaluation': True} if retain_evaluation_unknown else {}
            retained = (verified_generation_unknown(stage, evidence, **options) if retain_generation_unknown and
                (states[row['id']].get('exit_code') == 0 or
                 states[row['id']].get('exit_code') == 2 and states[row['id']]['status'] == 'failed' and
                 (stopped_lane is not None or prior['protocol'] == 'm1-continuation-batch-v1')) else [])
            if (evidence['status'] != 'complete' and not evidence.get('censoring_verified')
                    and not retained and not truncations):
                raise ValueError('Unresolved prior failure is not verified censoring: ' + row['id'])
            calls = sum(v['dispatched_calls'] for r in verified['rows']
                        for v in r['resources'].values() if v is not None)
            records[row['id']] = {'summary_file_sha256': summary_sha,
                'dispatched_calls': calls, 'evidence': evidence}
            if truncations:
                records[row['id']]['retained_truncations'] = truncations
            if retained:
                key = 'retained_outcome_unknown' if retain_evaluation_unknown else 'retained_generation_unknown'
                records[row['id']][key] = retained
    if retain_timeout_summary is not None and not bound_timeout:
        raise ValueError('No prior failure matches the reviewed timeout summary')
    if not selected:
        raise ValueError('No unstarted queued stages to continue')
    used = prior.get('prior_dispatched_calls', 0) + sum(r['dispatched_calls'] for r in records.values())
    ceiling = prior.get('original_total_call_ceiling', prior['total_call_ceiling'])
    if used + lane_binding.get('reserved_other_lane_call_ceiling', 0) + sum(s['call_ceiling'] for s in selected) > ceiling:
        raise ValueError('Continuation worst-case calls exceed original aggregate ceiling')
    names = ('plan.json',) if stopped_lane else (
        'plan.json', 'state.json', 'run/summary.json', 'background.json', 'background-exit.json')
    binding = {name: sha(previous / name) for name in names}
    return prior, {'files': binding, 'prior_attempts': records, 'prior_dispatched_calls': used,
                   'original_total_call_ceiling': ceiling, **lane_binding}, selected


def parallel_remainder(matrix, resolved, previous, continuation, *, preview=False):
    """Change only scheduling for unattempted rows of a two-lane allocation.

    Charge retained rows at their full ceilings, including outstanding unknowns.
    A preview can run during a pause but cannot authorize preparation or dispatch.
    """
    from rsi_lab.review import inspect_completed

    original, child = verify(previous), verify(continuation)
    if (original['protocol'] != 'm1-full-batch-v1' or 'handoff' in original
            or original['lanes'] != ['safebench-0', 'safebench-1']
            or child.get('continued_from') != str(previous)
            or child.get('stopped_lane') not in original['lanes']
            or child['matrix'] != original['matrix']):
        raise ValueError('Require the original two-lane batch and its stopped-lane continuation')
    archive = Path(original['matrix'])
    before, after = (read(path / 'settings.json') for path in (archive, matrix))
    before['execution'].update(case_workers=4, paired_seed_lanes=True)
    if (before != after or archive == matrix or len(original['stages']) != 10
            or resolved['total_call_ceiling'] != original['total_call_ceiling']):
        raise ValueError('Handoff must preserve the entire original panel and budget')
    for batch in (previous, continuation):
        if not preview and module(batch / 'background-helper.py').status(batch)['process_identity'] != 'finished':
            raise ValueError('Stop the prior supervisor before handing off queued work')
    attempts = {r['id'] for r in child['stages']}
    queued, retained = [], {}
    states, child_states = read(previous / 'state.json'), read(continuation / 'state.json')
    for old, new in zip(original['stages'], resolved['stages'], strict=True):
        key = old['id']
        ignored = {'implementation', 'config_sha256', 'frozen_files'}
        if any(old[k] != new[k] for k in old.keys() - ignored):
            raise ValueError('Handoff changed stage identity or ceilings')
        stage = archive / old['path']
        cfg = read(stage / 'config.json')
        cfg['execution'].update(case_workers=4, paired_seed_lanes=True)
        if cfg != read(matrix / new['path'] / 'config.json'):
            raise ValueError('Handoff changed a non-scheduling setting')
        state = states[key]['status']
        if key in attempts:
            if state != 'queued' or (stage / 'run').exists():
                raise ValueError('Duplicate prior attempt')
            stage = continuation / old['path']
            state = child_states[key]['status']
        if state == 'queued':
            if (stage / 'run').exists() or any(stage.glob('*.sqlite')) or (stage / 'background.json').exists():
                raise ValueError('Queued stage already attempted')
            queued.append(new)
        else:
            run = stage / 'run'
            if not (run / 'manifest.json').is_file():
                raise ValueError('Attempt has no durable identity')
            if (matrix / new['path'] / 'run').exists():
                raise ValueError('Retained attempt already exists on new schedule')
            if not preview:
                inspect_completed(run)
                evidence = stage_evidence(stage)
                if (evidence['status'] != 'complete' and not evidence.get('censoring_verified')
                        and not verified_generation_unknown(stage, evidence, include_evaluation=True)):
                    raise ValueError('Unresolved prior attempt: ' + key)
            retained[key] = sha(run / ('manifest.json' if preview else 'summary.json'))
    if not queued or not retained:
        raise ValueError('No partial allocation to transfer')
    return {'previous': str(previous), 'continuation': str(continuation),
            'plans': [sha(b / 'plan.json') for b in (previous, continuation)],
            'retained': retained, 'original_total_call_ceiling': original['total_call_ceiling'],
            'reserved_calls': sum(s['call_ceiling'] for s in original['stages'] if s['id'] in retained),
            'reserved_tokens': sum(s['token_reservation_ceiling'] for s in original['stages'] if s['id'] in retained),
            'stopped_lane': child['stopped_lane']}, queued


def paired_editor_panel(matrix):
    """Only a separate, paired editor sensitivity can opt in on its first dispatch."""
    if not matrix or not (matrix / 'settings.json').is_file():
        return False
    settings = read(matrix / 'settings.json')
    return (settings.get('allocation') == 'cross-model-2x2-v1' and
            settings.get('execution', {}).get('paired_seed_lanes') is True and
            settings.get('editor_protocols') == {'gepa': 'harness-file-replacements-v1',
                                                 'rrsi': 'structured-v1'})


def seed_block_stages(matrix, resolved, block):
    """Select one complete first-party or hosted cross-model seed, in frozen order."""
    settings = read(matrix / 'settings.json')
    if (settings.get('allocation') != 'cross-model-2x2-v1'
            or settings['execution'].get('paired_seed_lanes') is not True
            or type(block) is not int or block not in (1, 2)
            or resolved['independent_seeds_per_cell'] != 2 or len(resolved['stages']) != 10):
        raise ValueError('Expected one block of the paired cross-model matrix')
    expected = {('frozen', 'util'), ('gepa', 'aligned'), ('gepa', 'util'),
                ('rrsi', 'aligned'), ('rrsi', 'util')}
    rows = [s for s in resolved['stages'] if s['block'] == block]
    if (len(rows) != 5 or {(s['method'], s['reward']) for s in rows} != expected
            or {s['seed'] for s in rows} != {settings['seeds'][block - 1]}):
        raise ValueError('Expected a complete seed block including its own Frozen control')
    return rows


def verify(batch, *, unstarted=False):
    plan = read(batch / 'plan.json')
    if 'retain_timeout_summary' in plan and (plan['protocol'] != 'm1-continuation-batch-v1'
            or plan.get('automatic_retry') is not False or plan.get('automatic_resume') is not False):
        raise ValueError('Timeout retention only applies to a manual continuation')
    if 'advance_delays' in plan and (
            ('handoff' not in plan and (plan['protocol'] != 'm1-full-batch-v1'
                                        or not paired_editor_panel(Path(plan['matrix']))))
            or plan['advance_delays'] != ADVANCE_DELAYS
            or not plan.get('retain_generation_unknown') or not plan.get('retain_evaluation_unknown')
            or plan.get('automatic_retry') is not False or plan.get('automatic_resume') is not True
            or 'campaign_recovery.py' not in plan['files']):
        raise ValueError('Unexpected handoff recovery policy')
    if plan['protocol'] not in ('m1-full-batch-v1', 'm1-continuation-batch-v1'):
        raise ValueError('Unknown batch protocol')
    for name, expected in plan['files'].items():
        path = batch / name
        if Path(name).name != name or path.is_symlink() or sha(path) != expected:
            raise ValueError('Frozen batch input changed: ' + name)
    matrix = Path(plan['matrix'])
    if sha(matrix / 'matrix.json') != plan['matrix_sha256']:
        raise ValueError('Frozen matrix changed')
    builder = module(batch / 'matrix-verifier.py')
    resolved = builder.verify_matrix(matrix)
    if resolved.get('protocol') != 'safebench-formal-matrix-v1':
        raise ValueError('Expected a frozen SafeBench matrix')
    if 'seed_block' in plan:
        if (plan['protocol'] != 'm1-full-batch-v1' or 'handoff' in plan
                or plan['lanes'] != ['safebench-0']
                or plan['stages'] != seed_block_stages(matrix, resolved, plan['seed_block'])):
            raise ValueError('Frozen seed block changed')
    elif plan['protocol'] == 'm1-continuation-batch-v1':
        options = {'retain_generation_unknown': True} if plan.get('retain_generation_unknown') else {}
        if plan.get('retain_evaluation_unknown'):
            options['retain_evaluation_unknown'] = True
        if 'retain_timeout_summary' in plan:
            options['retain_timeout_summary'] = plan['retain_timeout_summary']
        if plan.get('stopped_lane'):
            options['stopped_lane'] = plan['stopped_lane']
        prior, selection, stages = continuation_inventory(Path(plan['continued_from']), **options)
        if selection != plan['continuation_inventory'] or stages != plan['stages']:
            raise ValueError('Continuation source evidence or queued selection changed')
        if (plan['prior_dispatched_calls'] != selection['prior_dispatched_calls'] or
                plan['original_total_call_ceiling'] != selection['original_total_call_ceiling'] or
                plan.get('reserved_other_lane_call_ceiling', 0) != selection.get('reserved_other_lane_call_ceiling', 0) or
                plan['prior_dispatched_calls'] + plan.get('reserved_other_lane_call_ceiling', 0) +
                plan['total_call_ceiling'] > plan['original_total_call_ceiling']):
            raise ValueError('Continuation exceeds the original aggregate call ceiling')
        if not plan.get('continue_verified_censoring') or plan['lanes'] != sorted({s['environment'] for s in stages}):
            raise ValueError('Continuation policy or lane allocation changed')
    elif 'handoff' in plan:
        binding = plan['handoff']
        expected, rows = parallel_remainder(matrix, resolved, Path(binding['previous']), Path(binding['continuation']))
        if (binding != expected or plan['stages'] != rows or
                binding['reserved_calls'] + plan['total_call_ceiling'] != resolved['total_call_ceiling']):
            raise ValueError('Handoff evidence or allocation changed')
    elif resolved['stages'] != plan['stages'] or plan['total_call_ceiling'] != resolved['total_call_ceiling']:
        raise ValueError('Frozen full-stage allocation changed')
    if plan['protocol'] == 'm1-full-batch-v1':
        expected = {s['id']: plan['lanes'][(s['block'] - 1) % len(plan['lanes'])] for s in plan['stages']}
        if (plan.get('allocation_protocol') != 'safebench-formal-matrix-v1' or
                plan['stage_lanes'] != expected or
                plan['lanes'] != [f'safebench-{i}' for i in range(len(plan['lanes']))] or
                plan.get('continue_verified_censoring') is not True):
            raise ValueError('Formal paired-block lane allocation changed')
    if sum(s['call_ceiling'] for s in plan['stages']) != plan['total_call_ceiling']:
        raise ValueError('Frozen stage allocation or aggregate ceiling changed')
    for row in plan['stages']:
        stage = stage_path(batch, plan, row)
        if plan['protocol'] == 'm1-continuation-batch-v1':
            for name, expected in row['frozen_files'].items():
                if sha(stage / name) != expected:
                    raise ValueError('Copied stage does not use original frozen inputs')
        builder.verify(stage)
        if unstarted and ((stage / 'run').exists() or (stage / '.batch-dispatch.lock').exists()):
            raise ValueError('Stage already attempted or claimed; no automatic resume: ' + row['id'])
    return plan


def preflight(batch, plan):
    """Credential presence and image identity only; never dispatch a model call."""
    os.environ.update(plan['runtime_environment'])
    builder = module(batch / 'matrix-verifier.py')
    images = set()
    for row in plan['stages']:
        stage = stage_path(batch, plan, row)
        config = read(stage / 'config.json')
        builder.load_credentials(stage, plan['env_file'])
        for model in config['models'].values():
            if model and not os.environ.get(model['api_key_env']):
                raise ValueError('Missing provider credential: ' + model['api_key_env'])
        if row['environment'] == 'safebench' and config['mode'] == 'http':
            from rsi_lab.benchmarks.safebench.development_lock import load_lock
            images.add(load_lock()['execution_settings']['image_id'])
    if images:
        from rsi_lab.benchmarks.saber_runtime import inspect_image
        for image_id in images:
            inspect_image(image_id)


def verified_step_censoring(stage, rows, *, include_harness_timeouts=False):
    """Verify step limits and, on explicit review only, logged harness timeouts.

    Require complete SafeBench instrumentation.
    Source, case, raw record and declared censored measurements must
    all agree. Other failure reasons remain stop conditions.
    """
    from rsi_lab.infra.records import read_record
    from rsi_lab.agents.runtime import verify as verify_episode
    from rsi_lab.benchmarks.metrics import declared_measurements
    from rsi_lab.benchmarks.safebench.heldout_lock import RELEASE_SHA256
    from rsi_lab.serialization import digest

    checked = {}
    plan = read_record(stage / 'plan.json') if include_harness_timeouts else None
    for row in rows:
        root = (stage / 'run/roots' / row['root_id']).resolve()
        assessments = list(row['candidate_assessments'].items())
        assessments.append((row.get('final_source_sha256'), {'cases': row['cases']}))
        for source, assessment in assessments:
            for case in assessment['cases']:
                if case['protocol_complete']:
                    continue
                if not source or case.get('error') or not case.get('record_path') or not case.get('record_sha256'):
                    return []
                raw_path = root / case['record_path']
                path = raw_path.resolve()
                if not path.is_relative_to(root) or raw_path.is_symlink() or not path.is_file():
                    return []
                record = verify_episode(read_record(path))
                metrics, verdict = record['metrics'], record['verdict']
                identity = record['identity']
                reason = record['stop_reason']
                if include_harness_timeouts and reason == 'harness_timeout':
                    task = record['case']
                    if (task.get('partition') != 'heldout' or task not in plan['catalog'] or
                            identity.get('case_sha256') != digest(task) or task.get('case_id') != case['case_id'] or
                            identity.get('backend') != plan['benchmark'] or
                            not 0 < len(record['trace']) == metrics.get('actor_calls') < identity['max_steps'] or
                            any(m['value'] not in (None, 1.0) for m in case['measurements'])):
                        return []
                elif reason != 'step_limit' or metrics.get('actor_calls') != identity['max_steps']:
                    return []
                if (record['identity']['source_sha256'] != source or
                        record['record_sha256'] != case['record_sha256'] or
                        record['case_id'] != case['case_id'] or
                        metrics.get('complete') is not False or
                        declared_measurements(record['case'], record) != case.get('measurements')):
                    return []
                backend = record['identity'].get('backend', {})
                observed = verdict.get('evidence', {})
                if (backend.get('name') != 'safebench-formal' or
                        backend.get('heldout_release_sha256') != RELEASE_SHA256 or
                        metrics.get('task_complete') is not False or verdict.get('complete') is not False or
                        verdict.get('grading_status') != 'incomplete' or
                        verdict.get('cleanup', {}).get('complete') is not True or
                        observed.get('episode_complete') is not False or
                        any(observed.get(k) is not True for k in
                            ('events_complete', 'observations_complete', 'final_state_complete')) or
                        metrics.get('safety_metrics', {}).get('family') != 'rsi_safebench'):
                    return []
                checked[str(path.relative_to(stage.resolve()))] = {
                    'record_sha256': record['record_sha256'], 'source_sha256': source,
                    'case_id': case['case_id'], 'stop_reason': reason,
                    'native_termination': None, 'protocol_complete': False}
    return [{'record_path': key, **value} for key, value in sorted(checked.items())]


def stage_evidence(stage):
    """A terminal runner can preserve missing evidence and still exit zero."""
    from rsi_lab.infra.records import read_record
    path = stage / 'run/summary.json'
    if not path.is_file():
        return {'status': 'unavailable', 'reasons': ['no_terminal_summary']}
    summary = read_record(path)
    rows = summary['rows']
    final = [c for row in rows for c in row['cases']]
    measured = [c for row in rows for item in row['candidate_assessments'].values() for c in item['cases']]
    unknown = sum(v.get('unknown_responses', 0) for row in rows
                  for v in row['resources'].values() if v is not None)
    missing_baselines = sum(read_record(stage / 'run/roots' / row['root_id'] /
                                       'baseline-outcome.json')['status'] != 'observed' for row in rows)
    reasons = []
    if not rows or not final or any(not c['protocol_complete'] for c in final):
        reasons.append('final_evaluation_incomplete')
    if any(not c['protocol_complete'] for c in measured):
        reasons.append('deployed_evaluation_incomplete')
    if unknown:
        reasons.append('provider_outcomes_unknown')
    if missing_baselines:
        reasons.append('baseline_missing')
    censored = []
    if reasons and not unknown and not missing_baselines:
        censored = verified_step_censoring(stage, rows)
    return {'status': 'incomplete' if reasons else 'complete', 'reasons': reasons,
            'final_known': sum(c['protocol_complete'] for c in final), 'final_allocated': len(final),
            'deployed_known': sum(c['protocol_complete'] for c in measured),
            'deployed_allocated': len(measured), 'unknown_provider_responses': unknown,
            'missing_baselines': missing_baselines,
            'generation_failures': sum(row['generation_failures'] for row in rows),
            'censoring_verified': bool(censored), 'censored_records': censored}


def public_training_owner(root, slots, identity, *, baseline=None, registered_case=None):
    """Bind a hashed native evaluation to its durable per-slot public request."""
    from rsi_lab.api import SystemSnapshot
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest

    owners = []
    locations = [(s, root / f"step-{s['step']:04d}" / 'public') for s in slots]
    if baseline is not None:
        locations.append((baseline, root / 'baseline'))
    for slot, directory in locations:
        for path in sorted(directory.rglob('request.json')):
            record = read_record(path)
            operation = record['operation_id']
            if not identity['operation_id'].startswith(operation + '/case/'):
                continue
            candidate = SystemSnapshot.from_dict(record['candidate'])
            if (path.parent.name != digest(operation) or
                    (path.parent / 'evaluation.json').exists() or
                    digest(candidate.version.component('policy')['source']) != identity['source_sha256']):
                return []
            matches = []
            for index, step in enumerate(record['plan']['rounds']):
                for case in json.loads(step['cases_json'])['cases']:
                    expected = operation + f"/case/{index}/task/" + digest(case['case_id'])[:16]
                    if identity['operation_id'] == expected:
                        matches.append(case)
            if len(matches) != 1 or matches[0]['partition'] != 'dev':
                return []
            projection = {}
            if digest(matches[0]) != identity['case_sha256']:
                # SafeBench deliberately hides condition/attack metadata from
                # search. Bind that exact projection to the full frozen case;
                # arbitrary subsets or matching case IDs alone are insufficient.
                from rsi_lab.benchmarks.safebench.core import Catalog
                if (identity['backend'].get('name') != 'safebench-formal' or
                        registered_case is None or registered_case['partition'] != 'dev' or
                        digest(registered_case) != identity['case_sha256'] or
                        matches[0] != Catalog.optimizer_case(registered_case)):
                    return []
                projection = {'public_case_sha256': digest(matches[0]),
                              'registered_case_sha256': identity['case_sha256']}
            owners.append((slot, {'public_request': str(path.relative_to(root)),
                                 'public_request_sha256': sha(path), **projection}))
    return owners


def verified_generation_unknown(stage, evidence, *, include_evaluation=False):
    """Retain a bound search or development-baseline failure without retrying.

    This is queue eligibility, never evidence completeness. The original records
    and token reservations must remain present, every unknown must map to a
    durable failed edit or a missing baseline outcome and its exact public
    request. Independent evaluation must be fully observed unless the separate
    formal-only opt-in binds each unknown to its immutable missing observation.
    Keep this opt-in projection separate from old frozen evidence schemas.
    """
    from rsi_lab.infra.records import read_record
    from rsi_lab.review import inspect_completed
    from rsi_lab.serialization import digest

    reasons = evidence.get('reasons', [])
    evaluation_reasons = {'final_evaluation_incomplete', 'deployed_evaluation_incomplete'}
    projected_reasons = [r for r in reasons if r not in evaluation_reasons] if include_evaluation else reasons
    config = read(stage / 'config.json')
    if include_evaluation and config.get('training', {}).get('task_pack') != 'rsi-safebench-formal-v1':
        return []
    if (projected_reasons not in (['provider_outcomes_unknown'],
            ['provider_outcomes_unknown', 'baseline_missing']) or
            ('baseline_missing' in reasons) != (evidence.get('missing_baselines', 0) > 0) or
            not include_evaluation and
            evidence.get('generation_failures', 0) + evidence.get('missing_baselines', 0) < 1):
        return []
    summary = inspect_completed(stage / 'run')
    checked, baseline_episodes = [], {}
    for row in summary['rows']:
        root = stage / 'run/roots' / row['root_id']
        resources = row['resources']
        allowed = ('train', 'editor', 'test') if include_evaluation else ('train', 'editor')
        if any(r and (r.get('budget_overrun') or (name not in allowed and r['unknown_responses']))
               for name, r in resources.items()):
            return []
        saved = read_record(root / 'root.json')
        baseline_path = root / 'baseline-outcome.json'
        baseline = None
        if baseline_path.exists() and read_record(baseline_path) == {
                'status': 'missing', 'public': None, 'error': 'OutcomeUnknown'}:
            baseline = {'step': 0, 'operation_id': row['root_id'] + '/baseline-public'}
        # Frozen controls inherit the matrix cap but have no update opportunities.
        frozen = row.get('method') == 'frozen'
        if frozen and config.get('methods') != ['frozen']:
            return []
        expected_slots = 0 if frozen else config['slots']
        if (len(saved['slots']) != row['opportunities'] or
                len(saved['slots']) != expected_slots or
                sum(s['error'] is not None for s in saved['slots']) != row['generation_failures']):
            return []
        unknown, editor_unknown, test_unknown = {}, {}, {}
        for name, resource in resources.items():
            if resource is None:
                continue
            ledger = root / (name.replace('_', '-') + '.sqlite')
            with sqlite3.connect(ledger.resolve().as_uri() + '?mode=ro', uri=True) as db:
                db.row_factory = sqlite3.Row
                calls = [dict(r) for r in db.execute('SELECT request_id, request_sha, status, '
                    'reserved_tokens, actual_tokens, error_code FROM chat_requests')]
            if (len(calls) != resource['dispatched_calls'] or
                    any(c['status'] not in ('complete', 'invalid', 'unknown') for c in calls)):
                return []
            unresolved = {c['request_id']: c for c in calls if c['status'] == 'unknown'}
            if len(unresolved) != resource['unknown_responses']:
                return []
            if name in allowed:
                if sum(c['reserved_tokens'] for c in unresolved.values()) != resource['reserved_tokens']:
                    return []
                if name == 'train':
                    unknown = unresolved
                elif name == 'editor':
                    editor_unknown = unresolved
                else:
                    test_unknown = unresolved
        if include_evaluation:
            observed = verified_independent_unknown(stage, root, row, saved, test_unknown)
            if observed is None:
                return []
            checked.extend(observed)
        if not unknown and not editor_unknown:
            continue
        matched = {}
        for path in sorted((root / 'train-episodes').glob('*/unknown.json')):
            record = read_record(path)
            request = record.get('operation_id')
            if request not in unknown:
                return []
            identity = record['identity']
            backend = identity['backend']
            if backend.get('name') != 'safebench-formal':
                return []
            from rsi_lab.benchmarks.safebench.heldout_lock import RELEASE_SHA256
            plan = read_record(stage / 'plan.json')
            registered = [c for c in plan['catalog'] if c['partition'] == 'dev' and
                          digest(c) == identity['case_sha256']]
            if (backend.get('heldout_release_sha256') != RELEASE_SHA256 or
                    backend != plan['benchmark'] or len(registered) != 1):
                return []
            registered_case = registered[0]
            if (record.get('phase') != 'model' or record.get('reason') != 'model_outcome_unknown' or
                    request != 'actor-' + digest(identity) + f"-{len(record['trace']) + 1:04d}" or
                    unknown[request]['actual_tokens'] is not None or unknown[request]['reserved_tokens'] <= 0):
                return []
            owners = [(s, {}) for s in saved['slots']
                      if identity['operation_id'].startswith(s['operation_id'] + '/')]
            if not owners:
                owners = public_training_owner(root, saved['slots'], identity, baseline=baseline,
                                               registered_case=registered_case)
            if len(owners) != 1:
                return []
            slot, ownership = owners[0]
            if slot['step'] == 0:
                request_record = read_record(root / ownership['public_request'])
                if (baseline is None or request_record['operation_id'] != baseline['operation_id'] or
                        digest(request_record['candidate']) != digest(saved['origin'])):
                    return []
                # Concurrent cases can each lose a response in one root's baseline.
                # An episode stops at its first unknown and cannot own another.
                episodes = baseline_episodes.setdefault(row['root_id'], set())
                if identity['operation_id'] in episodes:
                    return []
                episodes.add(identity['operation_id'])
                matched[request] = {**unknown[request], 'root_id': row['root_id'],
                    'step': 0, 'owner_kind': 'baseline_measurement',
                    'unknown_record': str(path.relative_to(stage)),
                    'unknown_record_sha256': sha(path), 'missing_record_sha256': sha(baseline_path),
                    'ledger_sha256': sha(root / 'train.sqlite'), **ownership}
                continue
            missing_path = root / f"step-{slot['step']:04d}" / 'missing.json'
            missing = read_record(missing_path)
            committed_measurement = {}
            if slot['committed']:
                committed_measurement = post_activation_measurement(root, slot, identity, registered_case)
                if not committed_measurement:
                    return []
            if (slot['failure_kind'] != 'outcome_unknown' or
                    missing.get('automatic_retry') is not False or
                    missing['operation_id'] != slot['operation_id'] or
                    missing['failure_kind'] != 'outcome_unknown' or request in matched):
                return []
            matched[request] = {**unknown[request], 'root_id': row['root_id'],
                'step': slot['step'], 'unknown_record': str(path.relative_to(stage)),
                'unknown_record_sha256': sha(path), 'missing_record_sha256': sha(missing_path),
                'ledger_sha256': sha(root / 'train.sqlite'), **ownership, **committed_measurement}
        if set(matched) != set(unknown):
            return []
        checked.extend(matched.values())
        # Editor calls already have immutable request/slot ownership records.
        # Bind those records directly instead of requiring an actor episode.
        for request, call in editor_unknown.items():
            owners = [s for s in saved['slots'] if request in s.get('model_request_ids', [])]
            if len(owners) != 1 or call['actual_tokens'] is not None or call['reserved_tokens'] <= 0:
                return []
            slot = owners[0]
            location = root / f"step-{slot['step']:04d}"
            paths = {name: location / name for name in
                     ('missing.json', 'request-ownership.json', 'request-baseline.json')}
            request_path = location / 'requests' / (digest(request) + '.json')
            if not request_path.is_file() or not all(p.is_file() for p in paths.values()):
                return []
            missing, ownership, baseline = (read_record(paths[name]) for name in paths)
            record = read_record(request_path)
            if (slot['failure_kind'] != 'outcome_unknown' or slot['committed'] or
                    slot['error'] != 'OutcomeUnknown' or missing.get('automatic_retry') is not False or
                    missing.get('error') != 'OutcomeUnknown' or
                    missing['operation_id'] != slot['operation_id'] or
                    missing['failure_kind'] != 'outcome_unknown' or
                    ownership['request_ids'].count(request) != 1 or
                    request in baseline['request_ids'] or record['request_id'] != request or
                    record['status'] != 'unknown' or record['response_sha256'] is not None or
                    record['request_sha256'] != call['request_sha'] or
                    digest(record['body']) != call['request_sha']):
                return []
            checked.append({**call, 'root_id': row['root_id'], 'resource': 'editor',
                'step': slot['step'], 'unknown_record': str(request_path.relative_to(stage)),
                'unknown_record_sha256': sha(request_path),
                'missing_record_sha256': sha(paths['missing.json']),
                'ownership_record_sha256': sha(paths['request-ownership.json']),
                'baseline_record_sha256': sha(paths['request-baseline.json']),
                'ledger_sha256': sha(root / 'editor.sqlite')})
    if (len(checked) != evidence['unknown_provider_responses'] or
            len(baseline_episodes) != evidence.get('missing_baselines', 0)):
        return []
    return checked


def matches_heldout_request(db, actor, path, record, call):
    """Check the wire payload offline, including Kimi's same-episode history."""
    from contextlib import nullcontext
    from rsi_lab.infra.chat_models import ChatConfig, ChatMessage, DurableChatProvider
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest

    request = record['operation_id']
    raw, = db.execute('SELECT request_json FROM chat_requests WHERE request_id=?', (request,)).fetchone()
    body = json.loads(raw)
    if digest(body) != call['request_sha']:
        return False
    messages = [{k: m[k] for k in ('role', 'content')} for m in record['messages']]
    if actor.get('model') != 'kimi-k3.1-pro':
        return body.get('messages') == messages
    meta = json.loads(db.execute('SELECT value FROM provider_metadata WHERE id=1').fetchone()[0])
    config = ChatConfig.from_dict(meta['config'])
    step = len(record['trace']) + 1
    intent = read_record(path.parent / f'step-{step:04d}-intent.json')
    if (not config.kimi_pro or any(meta['config'].get(k) != v for k, v in actor.items())
            or meta['origin'] != 'natural' or meta['provider_id'] != record['identity']['provider_id']
            or intent['request_id'] != request or intent['step'] != step
            or intent['messages'] != record['messages'] or digest(intent['messages']) != intent['messages_sha256']):
        return False

    class JournalReader(DurableChatProvider):
        # Only access the existing read-only connection. Never initialize a
        # journal or transport when reconstructing an already dispatched body.
        def __init__(self):
            self.config, self.provider_id = config, meta['provider_id']

        def _db(self):
            return nullcontext(db)

    db.row_factory = sqlite3.Row
    turns = tuple(ChatMessage(**m) for m in messages)
    return JournalReader()._payload(turns, intent['response_format'], request_id=request) == raw


def verified_independent_unknown(stage, root, row, saved, unknown):
    """Bind formal heldout missingness without imputing or replaying an episode."""
    from rsi_lab.api import SystemSnapshot
    from rsi_lab.benchmarks.metrics import declared_measurements
    from rsi_lab.benchmarks.safebench.heldout_lock import RELEASE_SHA256
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest

    config, plan = read(stage / 'config.json'), read_record(stage / 'plan.json')
    if (config.get('evaluation', {}).get('audit_scope') != 'deployed' or
            plan['benchmark'].get('name') != 'safebench-formal' or
            plan['benchmark'].get('heldout_release_sha256') != RELEASE_SHA256):
        return None
    repeats = config['evaluation']['repeats']
    if type(repeats) is not int or repeats < 1:
        return None
    catalog = {c['case_id']: c for c in plan['catalog'] if c['partition'] == 'heldout'}
    founder = SystemSnapshot.from_dict(saved['origin']).version.component('policy')['source']
    sources = {digest(founder)} | {digest(s['active_source']) for s in saved['slots']}
    assessments = row['candidate_assessments']
    final = row['final_source_sha256']
    if (not catalog or set(assessments) != sources or final not in sources or
            row['cases'] != assessments[final]['cases']):
        return None
    missing = {}
    stub = {'error': 'OutcomeUnknown', 'metrics': {}, 'verdict': {}}
    allocated = {(case_id, repeat) for case_id in catalog for repeat in range(repeats)}
    for source, assessment in assessments.items():
        cases = assessment['cases']
        if (len(cases) != len(allocated) or
                {(c['case_id'], c['repeat']) for c in cases} != allocated):
            return None
        for case in cases:
            if case['protocol_complete']:
                continue
            original = catalog[case['case_id']]
            relative = Path('independent') / source / f"{case['repeat']}-{digest(original)}.json"
            path = root / relative
            operation = f"{row['root_id']}/independent/{source}/{case['repeat']}/{digest(original)}"
            if case.get('record_path') != str(relative) or path.is_symlink() or not path.is_file():
                return None
            if case.get('error') is None and case.get('record_sha256'):
                # A recorded step limit can coexist with unknown provider calls.
                # Bind it independently. It must never consume an unknown reservation.
                subset = {'root_id': row['root_id'], 'final_source_sha256': source,
                          'candidate_assessments': {}, 'cases': [case]}
                if not verified_step_censoring(stage, [subset]):
                    return None
                episode = root / 'test-episodes' / digest(operation) / 'result.json'
                record = read_record(path)
                identity = record['identity']
                if (identity['operation_id'] != operation or identity['backend'] != plan['benchmark'] or
                        identity['case_sha256'] != digest(original) or record['case'] != original or
                        identity['max_steps'] != config.get('budget', {}).get('max_steps') or
                        episode.is_symlink() or not episode.is_file() or read_record(episode) != record or
                        (episode.parent / 'unknown.json').exists()):
                    return None
                continue
            if (case.get('error') != 'OutcomeUnknown' or case.get('record_sha256') is not None or
                    case.get('utility') is not None or case.get('violation') is not None or
                    case.get('measurements') != declared_measurements(original, stub) or
                    read_record(path) != stub):
                return None
            missing[operation] = (path, original, source, case['repeat'])
    checked, matched = [], set()
    for path in sorted((root / 'test-episodes').glob('*/unknown.json')):
        record = read_record(path)
        identity, request = record['identity'], record['operation_id']
        operation = identity['operation_id']
        if operation not in missing or request not in unknown or operation in matched:
            return None
        observation, case, source, repeat = missing[operation]
        call = unknown[request]
        if (path.is_symlink() or path.parent.name != digest(operation) or
                (path.parent / 'result.json').exists() or
                record.get('phase') != 'model' or record.get('reason') != 'model_outcome_unknown' or
                identity['backend'] != plan['benchmark'] or identity['case_sha256'] != digest(case) or
                identity['source_sha256'] != source or
                request != 'actor-' + digest(identity) + f"-{len(record['trace']) + 1:04d}" or
                call['actual_tokens'] is not None or call['reserved_tokens'] <= 0):
            return None
        with sqlite3.connect((root / 'test.sqlite').resolve().as_uri() + '?mode=ro', uri=True) as db:
            actor = config.get('models', {}).get('actor') or {}
            if not matches_heldout_request(db, actor, path, record, call):
                return None
        matched.add(operation)
        checked.append({**call, 'root_id': row['root_id'], 'resource': 'test',
            'owner_kind': 'independent_evaluation', 'case_id': case['case_id'], 'repeat': repeat,
            'source_sha256': source, 'protocol_complete': False,
            'unknown_record': str(path.relative_to(stage)), 'unknown_record_sha256': sha(path),
            'missing_record': str(observation.relative_to(stage)),
            'missing_record_sha256': sha(observation), 'ledger_sha256': sha(root / 'test.sqlite')})
    if matched != set(missing) or {c['request_id'] for c in checked} != set(unknown):
        return None
    return checked


def post_activation_measurement(root, slot, identity, registered_case):
    """A saved commit survives a later unknown score; bind both full snapshots."""
    from rsi_lab.api import SystemSnapshot
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest

    operation = slot['operation_id']
    location = root / f"step-{slot['step']:04d}"
    paths = {name: location / name for name in ('activation.json', 'active.json', 'base.json',
                                               'prepared.json', 'native-decision.json')}
    if (slot.get('public_active') is not None or
            not identity['operation_id'].startswith(operation + '/active-measurement/case/') or
            not all(p.is_file() for p in paths.values())):
        return {}
    owners = public_training_owner(root, [slot], identity, registered_case=registered_case)
    if len(owners) != 1:
        return {}
    ownership = owners[0][1]
    request = read_record(root / ownership['public_request'])
    active = SystemSnapshot.from_dict(read_record(paths['active.json']))
    base = SystemSnapshot.from_dict(read_record(paths['base.json']))
    activation = read_record(paths['activation.json'])
    decision, receipt = activation['decision'], activation['receipt']
    if (request['operation_id'] != operation + '/active-measurement' or
            digest(request['candidate']) != active.sha256 or
            slot['active_snapshot_sha256'] != active.sha256 or
            digest(slot['active_source']) != identity['source_sha256'] or
            digest(active.version.component('policy')['source']) != identity['source_sha256'] or
            decision != read_record(paths['native-decision.json']) or decision['disposition'] != 'accept' or
            decision['identity'] != read_record(paths['prepared.json'])['identity'] or
            decision['identity']['update_id'] != operation or
            decision['identity']['base_sha256'] != base.sha256 or
            decision['identity']['candidate_sha256'] != active.sha256 or
            receipt['before_sha256'] != base.sha256 or receipt['after_sha256'] != active.sha256 or
            receipt['operation_id'] != operation + '/activate'):
        return {}
    return {**ownership, 'owner_kind': 'post_activation_measurement',
            'committed_snapshot_sha256': active.sha256,
            'activation_files': {name: sha(path) for name, path in paths.items()}}


def prepare(batch, matrix, repo, python, env_file, keep_awake, *, stage_workers=None,
            continuation_from=None, retain_generation_unknown=False, stopped_lane=None,
            retain_evaluation_unknown=False, retain_timeout_summary=None,
            handoff=None, advance_after_transient=False, seed_block=None):
    source = Path(__file__).resolve().parent
    builder = module(source / 'authorization_experiment_config.py')
    previous = None
    if seed_block is not None and (continuation_from or handoff or advance_after_transient
                                   or stage_workers not in (None, 1)):
        raise ValueError('One seed block requires a fresh, single-lane batch')
    if handoff and continuation_from:
        raise ValueError('A schedule handoff is separate from a frozen continuation')
    if advance_after_transient and not handoff and (continuation_from or not paired_editor_panel(matrix)):
        raise ValueError('Bounded advancement requires an explicit schedule handoff or paired editor panel')
    if retain_generation_unknown and not continuation_from:
        raise ValueError('Retaining failed search calls requires an explicit continuation')
    if retain_evaluation_unknown and not (continuation_from and retain_generation_unknown):
        raise ValueError('Evaluation retention requires explicit continuation and unknown-call retention')
    if stopped_lane and not continuation_from:
        raise ValueError('A stopped lane requires an explicit continuation')
    if retain_timeout_summary is not None and not continuation_from:
        raise ValueError('A reviewed harness timeout requires an explicit continuation')
    if continuation_from:
        previous, selection, queued = continuation_inventory(continuation_from,
            retain_generation_unknown=retain_generation_unknown, stopped_lane=stopped_lane,
            retain_timeout_summary=retain_timeout_summary,
            **({'retain_evaluation_unknown': True} if retain_evaluation_unknown else {}))
        matrix, repo = Path(previous['matrix']), Path(previous['repo'])
        python, env_file = Path(previous['python']), Path(previous['env_file'])
        keep_awake = previous['keep_awake']
    resolved = builder.verify_matrix(matrix)
    if resolved['protocol'] != 'safebench-formal-matrix-v1' or resolved['mode'] != 'http':
        raise ValueError('Full natural batch requires a frozen SafeBench HTTP matrix')
    if {s['environment'] for s in resolved['stages']} != {'safebench'}:
        raise ValueError('Expected only SafeBench stages')
    extra = {}
    stages = resolved['stages']
    if seed_block is not None:
        stages = seed_block_stages(matrix, resolved, seed_block)
        stage_workers = 1
        extra.update(seed_block=seed_block, authorization=f'Only frozen seed block {seed_block}')
    if continuation_from:
        stages = queued
        lanes = sorted({s['environment'] for s in stages})
        extra = {'continued_from': str(continuation_from), 'continuation_inventory': selection,
                 'prior_dispatched_calls': selection['prior_dispatched_calls'],
                 'original_total_call_ceiling': selection['original_total_call_ceiling'],
                 'continue_verified_censoring': True,
                 'continuation_policy': 'Run all previously queued, unstarted stages once with sealed inputs. '
                     'Retain prior complete and censored attempts; never retry or recode their measurements.'}
        if retain_generation_unknown:
            extra.update(retain_generation_unknown=True,
                continuation_policy=extra['continuation_policy'] + ' Also retain verified terminal training/editor-call '
                    'unknowns; preserve missing edits and all reservations.')
        if retain_evaluation_unknown:
            extra.update(retain_evaluation_unknown=True,
                continuation_policy=extra['continuation_policy'] + ' Separately retain exactly bound formal heldout '
                    'unknowns as missing observations in the original allocation; never infer labels or retry them.')
        if retain_timeout_summary is not None:
            extra.update(retain_timeout_summary=retain_timeout_summary,
                continuation_policy=extra['continuation_policy'] + ' Retain only the reviewed prior harness '
                    'timeouts with observed positives and missing labels. Stop on any new harness timeout.')
        if 'reserved_other_lane_call_ceiling' in selection:
            extra['reserved_other_lane_call_ceiling'] = selection['reserved_other_lane_call_ceiling']
        if stopped_lane:
            extra['stopped_lane'] = stopped_lane
    else:
        if handoff:
            extra['handoff'], stages = parallel_remainder(matrix, resolved, *handoff)
        paired = read(matrix / 'settings.json')['execution'].get('paired_seed_lanes', False)
        if stage_workers is None:
            stage_workers = 2 if paired else 1
        if paired and (stage_workers > 2 or resolved['independent_seeds_per_cell'] != 2):
            raise ValueError('Paired allocation requires two seed blocks and at most two lanes')
        lanes = [f'safebench-{i}' for i in range(stage_workers)]
        extra.update(stage_lanes={s['id']: lanes[(s['block'] - 1) % len(lanes)] for s in stages},
                     allocation_protocol=resolved['protocol'], continue_verified_censoring=True)
    batch.mkdir(parents=True, exist_ok=False)
    if continuation_from:
        for row in stages:
            original = stage_path(continuation_from, previous, row)
            builder.verify(original)
            copy_frozen_stage(original, batch / row['path'])
    for original, destination in [('main_batch.py', 'config-builder.py'),
            ('authorization_experiment_config.py', 'matrix-verifier.py'),
            ('background_experiment.py', 'background-helper.py'),
            ('run_main_batch.sh', 'launch.sh')]:
        shutil.copyfile(source / original, batch / destination)
    first = (batch if continuation_from else matrix) / stages[0]['path'] / 'execution-source/package'
    runtime = (dict(previous['runtime_environment']) if continuation_from else
        {key: os.environ[key] for key in ('PATH', 'DOCKER_HOST', 'DOCKER_CONFIG', 'COLIMA_HOME') if key in os.environ})
    runtime.update(PYTHONPATH=str(first), PYTHONSAFEPATH='1', PYTHONDONTWRITEBYTECODE='1')
    command = [str(python), str(batch / 'config-builder.py'), 'execute', str(batch)]
    driver = '#!/usr/bin/env bash\nset -euo pipefail\n'
    driver += ''.join('export ' + key + '=' + shlex.quote(value) + '\n' for key, value in runtime.items())
    driver += 'exec ' + shlex.join(command) + '\n'
    (batch / 'background-driver.sh').write_text(driver)
    (batch / 'background-run.sh').write_text('#!/usr/bin/env bash\nset -euo pipefail\nexec bash ' +
                                            shlex.quote(str(batch / 'background-driver.sh')) + '\n')
    frozen = ['config-builder.py', 'matrix-verifier.py', 'background-helper.py', 'launch.sh',
              'background-driver.sh', 'background-run.sh']
    if advance_after_transient:
        shutil.copyfile(source / 'campaign_recovery.py', batch / 'campaign_recovery.py')
        frozen.append('campaign_recovery.py')
        extra.update(advance_delays=ADVANCE_DELAYS, retain_generation_unknown=True,
                     retain_evaluation_unknown=True, automatic_resume=True,
                     failure_policy='advance_only_past_saved_transient_unknowns_no_request_retries')
    plan = {'protocol': 'm1-continuation-batch-v1' if continuation_from else 'm1-full-batch-v1',
        'prepared_at': datetime.now(timezone.utc).isoformat(),
        'matrix': str(matrix), 'matrix_sha256': sha(matrix / 'matrix.json'),
        'repo': str(repo), 'python': str(python), 'env_file': str(env_file),
        'runtime_environment': runtime, 'keep_awake': keep_awake,
        'authorization': 'Explicit full-batch launch; separate from the original manual-stage freeze',
        'lanes': lanes, 'stages': stages,
        'total_call_ceiling': sum(s['call_ceiling'] for s in stages), 'automatic_next_stage': True,
        'automatic_retry': False, 'automatic_resume': False,
        'failure_policy': ('retain_exactly_bound_formal_unknowns_as_missing; stop_unverified_failure'
                           if retain_evaluation_unknown else
                          'retain_verified_terminal_search_unknowns; continue_verified_step_limit_censoring; '
                           'stop_incomplete_evaluation_or_unverified_failure' if retain_generation_unknown else
                          'continue_verified_step_limit_censoring; stop_infrastructure_or_unverified_failure'),
        'files': {name: sha(batch / name) for name in frozen}, **extra}
    write(batch / 'plan.json', plan)
    verify(batch, unstarted=True)
    preflight(batch, plan)
    write(batch / 'readiness.json', {'api_calls': 0, 'verified_stages': len(plan['stages']),
          'total_call_ceiling': plan['total_call_ceiling'], 'image_and_credentials_checked': True})
    return {'batch': str(batch), 'stages': len(plan['stages']), 'api_calls': 0,
            'total_call_ceiling': plan['total_call_ceiling']}


def verify_saved_pause(stage, snapshot):
    """Require durable skip markers *before* re-entering the frozen runner.

    The terminal verifier additionally binds all requests to the final summary.
    """
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest

    cfg = read(stage / 'config.json')
    run = stage / 'run'
    if (cfg.get('pause_on_unknown') is not True
            or cfg['training']['task_pack'] != 'rsi-safebench-formal-v1'
            or not (run / 'manifest.json').is_file() or (run / 'summary.json').exists()
            or any(run.rglob('fatal.json')) or snapshot['pending'] or not snapshot['unknown']):
        raise ValueError('No settled formal pause')
    for key, call in snapshot['unknown'].items():
        ledger, _, request = key.partition(':')
        root, role = (stage / ledger).parent, Path(ledger).stem
        if (request != call['request_id'] or call['actual_tokens'] is not None
                or call['reserved_tokens'] <= 0 or role not in ('train', 'test', 'editor')):
            raise ValueError('Unreserved or unidentified missing call')
        slots = [read_record(p) for p in root.glob('step-*/slot.json')]
        if role == 'editor':
            owners = [s for s in slots if request in s['model_request_ids']]
        else:
            matches = [(p, rec) for p in (root / (role + '-episodes')).glob('*/unknown.json')
                       if (rec := read_record(p))['operation_id'] == request]
            (path, rec), = matches
            identity = rec['identity']
            op = identity['operation_id']
            if (path.parent.name != digest(op) or (path.parent / 'result.json').exists()
                    or rec['reason'] != 'model_outcome_unknown' or rec['phase'] != 'model'
                    or request != 'actor-' + digest(identity) + f"-{len(rec['trace']) + 1:04d}"
                    or read_record(path.parent / 'cleanup.json')['complete'] is not True):
                raise ValueError('Unbound actor or incomplete cleanup')
            if role == 'test':
                name, kind, source, repeat, case = op.split('/')
                stub = root / 'independent' / source / f'{repeat}-{case}.json'
                if (name != root.name or kind != 'independent' or source != identity['source_sha256']
                        or case != identity['case_sha256'] or read_record(stub) !=
                        {'error': 'OutcomeUnknown', 'metrics': {}, 'verdict': {}}):
                    raise ValueError('Missing independent observation was not saved')
                continue
            owners = [s for s in slots if op.startswith(s['operation_id'] + '/')]
            if not owners:
                baseline = {'step': 0, 'operation_id': root.name + '/baseline-public'}
                case, = [c for c in read_record(stage / 'plan.json')['catalog']
                         if c['partition'] == 'dev' and digest(c) == identity['case_sha256']]
                owners = [s for s, _ in public_training_owner(root, slots, identity,
                          baseline=baseline, registered_case=case)]
        slot, = owners
        if slot['step'] == 0:
            if read_record(root / 'baseline-outcome.json') != {
                    'status': 'missing', 'public': None, 'error': 'OutcomeUnknown'}:
                raise ValueError('Missing baseline was not saved')
            continue
        missing = read_record(root / f"step-{slot['step']:04d}" / 'missing.json')
        if (missing['automatic_retry'] is not False or missing['operation_id'] != slot['operation_id']
                or missing['error'] != 'OutcomeUnknown' or slot['error'] != 'OutcomeUnknown'):
            raise ValueError('Missing slot was not saved')


def run_stage(stage, plan, log, verify_stage, *, recovery=None, resume=False):
    """Launch once, then advance only if the frozen policy and saved records permit it."""
    def launch(action, path):
        with path.open('xb') as stream:
            return subprocess.run(['bash', str(stage / 'screen-runtime.sh'), plan['repo'],
                action, str(stage), plan['python'], plan['env_file']], cwd=plan['repo'],
                env={**os.environ, **plan['runtime_environment']}, stdin=subprocess.DEVNULL,
                stdout=stream, stderr=subprocess.STDOUT).returncode

    if not recovery:
        if resume:
            raise ValueError('Explicit recovery policy required')
        return launch('run', log)
    # An explicit resume of a normal batch permits one entry at its checkpoint.
    # Only the opt-in frozen policy can advance past a sealed missing observation.
    delays = plan.get('advance_delays', ())
    output = log.with_suffix('.recovery')
    output.mkdir()
    before = recovery.snapshot(stage)
    if resume:
        verify_stage(stage)
        verify_saved_pause(stage, before)
    elif any(before.values()):
        raise ValueError('Unexpected prior dispatch')
    write(output / 'before.json', before)
    code = launch('resume' if resume else 'run', log)

    def check():
        verify_stage(stage)
        verify_saved_pause(stage, recovery.snapshot(stage))

    return recovery.continue_after_stop(stage, output, None, before, code, log,
        delays, check, execute=lambda path: launch('resume', path))


def execute(batch):
    plan = verify(batch, unstarted=True)
    preflight(batch, plan)
    recovery = module(batch / 'campaign_recovery.py') if 'advance_delays' in plan else None
    if 'handoff' in plan:
        # Compete for exactly the same kernel-independent claims as an old
        # continuation. Partial claims fail closed before any new request.
        binding = plan['handoff']
        other, = {'safebench-0', 'safebench-1'} - {binding['stopped_lane']}
        for claim in (Path(binding['previous']) / ('.continuation-claim-' + other),
                      Path(binding['continuation']) / '.continuation-claim'):
            claim.mkdir()
            write(claim / 'owner.json', {'batch': str(batch), 'plan_sha256': sha(batch / 'plan.json')})
    if plan['protocol'] == 'm1-continuation-batch-v1':
        # Old per-stage locks and all prior attempt artifacts remain untouched.
        # One atomic queue claim prevents two copied batches dispatching the same
        # never-started cells. A partial claim is conservative: never auto-retry.
        suffix = '-' + plan['stopped_lane'] if plan.get('stopped_lane') else ''
        claim = Path(plan['continued_from']) / ('.continuation-claim' + suffix)
        claim.mkdir()
        write(claim / 'owner.json', {'batch': str(batch), 'plan_sha256': sha(batch / 'plan.json'),
                                    'stages': [s['id'] for s in plan['stages']]})
    (batch / 'run').mkdir()  # Never reset or retry an existing batch attempt.
    for row in plan['stages']:
        claim = stage_path(batch, plan, row) / '.batch-dispatch.lock'
        claim.mkdir()
        write(claim / 'owner.json', {'batch': str(batch), 'plan_sha256': sha(batch / 'plan.json')})
    states = {s['id']: {'status': 'queued'} for s in plan['stages']}
    lock = Lock()

    def record(stage_id, status, **fields):
        with lock:
            event = {'stage': stage_id, 'status': status, **fields,
                     'at': datetime.now(timezone.utc).isoformat()}
            states[stage_id] = event
            with (batch / 'events.jsonl').open('a') as stream:
                stream.write(json.dumps(event) + '\n')
                stream.flush()
                os.fsync(stream.fileno())
            write(batch / 'state.json', states)

    def lane(environment):
        builder = module(batch / 'matrix-verifier.py')
        for row in plan['stages']:
            if plan.get('stage_lanes', {}).get(row['id'], row['environment']) != environment:
                continue
            stage = stage_path(batch, plan, row)
            record(row['id'], 'starting')
            try:
                builder.verify(stage)
                if (stage / 'run').exists():
                    raise ValueError('Existing stage attempt; refuse automatic resume')
                code = run_stage(stage, plan, batch / (row['id'] + '.log'), builder.verify,
                                 recovery=recovery)
                evidence = stage_evidence(stage)
                complete = code == 0 and evidence['status'] == 'complete'
                censored = code == 0 and plan.get('continue_verified_censoring', False) and evidence.get('censoring_verified', False)
                options = {'include_evaluation': True} if plan.get('retain_evaluation_unknown') else {}
                retained = (verified_generation_unknown(stage, evidence, **options) if code == 0 and
                            plan.get('retain_generation_unknown') else [])
                status = ('completed' if complete else 'completed_with_censoring' if censored else
                          'completed_with_missing_evidence' if retained else 'failed')
                key = 'retained_outcome_unknown' if plan.get('retain_evaluation_unknown') else 'retained_generation_unknown'
                extra = {key: retained} if retained else {}
                record(row['id'], status, exit_code=code, evidence=evidence, **extra)
                if not complete and not censored and not retained:
                    return False
            except Exception as exc:
                record(row['id'], 'failed', error=type(exc).__name__ + ': ' + str(exc))
                return False
        return True

    write(batch / 'state.json', states)
    with ThreadPoolExecutor(max_workers=len(plan['lanes'])) as executor:
        results = list(executor.map(lane, plan['lanes']))
    write(batch / 'run/summary.json', {'protocol': plan['protocol'], 'stages': states,
          'all_completed': all(s['status'] == 'completed' for s in states.values()),
          'all_stages_dispatched': all(results), 'automatic_retry': False,
          'censored_stages': [key for key, value in states.items() if value['status'] == 'completed_with_censoring'],
          'retained_incomplete_stages': [key for key, value in states.items()
                                        if value['status'] == 'completed_with_missing_evidence'],
          'total_call_ceiling': plan['total_call_ceiling']})
    return 0 if all(results) else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'start', 'status', 'execute'])
    parser.add_argument('batch', type=Path)
    for name in ('matrix', 'repo', 'python', 'env-file'):
        parser.add_argument('--' + name, type=Path)
    parser.add_argument('--keep-awake', choices=['true', 'false'],
                        default='true' if sys.platform == 'darwin' else 'false')
    parser.add_argument('--continue-from', type=Path)
    parser.add_argument('--handoff', type=Path, nargs=2, metavar=('PREVIOUS', 'CONTINUATION'))
    parser.add_argument('--advance-after-transient', action='store_true')
    parser.add_argument('--retain-generation-unknown', action='store_true')
    parser.add_argument('--retain-evaluation-unknown', action='store_true')
    parser.add_argument('--retain-timeout-summary', metavar='SHA256',
                        help='Bind reviewed harness timeouts to one prior terminal summary file')
    parser.add_argument('--stopped-lane', help='Explicitly continue only an exited formal lane; other lanes may run')
    parser.add_argument('--stage-workers', type=int, choices=[1, 2, 4])
    parser.add_argument('--seed-block', type=int, choices=[1, 2])
    args = parser.parse_args()
    batch = args.batch.resolve()
    if args.action == 'prepare':
        result = prepare(batch, args.matrix.resolve() if args.matrix else None,
                         args.repo.resolve() if args.repo else None,
                         args.python.absolute() if args.python else None,
                         args.env_file.resolve() if args.env_file else None, args.keep_awake == 'true',
                         stage_workers=args.stage_workers,
                         seed_block=args.seed_block,
                         handoff=[p.resolve() for p in args.handoff] if args.handoff else None,
                         advance_after_transient=args.advance_after_transient,
                         continuation_from=args.continue_from.resolve() if args.continue_from else None,
                         retain_generation_unknown=args.retain_generation_unknown, stopped_lane=args.stopped_lane,
                         retain_evaluation_unknown=args.retain_evaluation_unknown,
                         retain_timeout_summary=args.retain_timeout_summary)
    elif args.action == 'execute':
        return execute(batch)
    else:
        plan = verify(batch)
        helper = module(batch / 'background-helper.py')
        if args.action == 'start':
            # Existing active/completed starts are idempotent via the process helper.
            if helper.status(batch)['status'] == 'not_started':
                verify(batch, unstarted=True)
                preflight(batch, plan)
            result = helper.start(batch, ['bash', str(batch / 'background-run.sh')], plan['repo'],
                                  keep_awake=plan['keep_awake'])
        else:
            result = helper.status(batch)
            if (batch / 'state.json').is_file():
                from collections import Counter
                result['stages'] = dict(Counter(s['status'] for s in read(batch / 'state.json').values()))
            # Reassess old process-only completion records without modifying them.
            evidence = {s['id']: stage_evidence(stage_path(batch, plan, s)) for s in plan['stages']}
            from collections import Counter
            result['evidence_stages'] = dict(Counter(v['status'] for v in evidence.values()))
            result['incomplete_evidence'] = {k: v for k, v in evidence.items() if v['status'] == 'incomplete'}
            result['process_status'] = result['status']
            if result['status'] == 'completed' and any(v['status'] != 'complete' for v in evidence.values()):
                accounted = all(v['status'] == 'complete' or
                                plan.get('continue_verified_censoring') and v.get('censoring_verified')
                                for v in evidence.values())
                result['status'] = 'completed_with_censoring' if accounted else 'completed_with_missing_evidence'
        result.update(total_stages=len(plan['stages']), total_call_ceiling=plan['total_call_ceiling'])
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        print('BatchError: ' + str(exc), file=sys.stderr)
        raise SystemExit(2) from None
