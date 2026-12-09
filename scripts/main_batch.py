"""Full-matrix process coordination; experiments still use their frozen Bash runner.

One sequential lane per environment, no automatic retry/resume, no new selection
or scoring implementation. A failed stage stops its lane; the other independent
environment can finish. Frozen inputs and API ceilings are never edited.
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
import subprocess
import sys
from threading import Lock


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


def verify(batch, *, unstarted=False):
    plan = read(batch / 'plan.json')
    if plan['protocol'] != 'm1-full-batch-v1':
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
    if (resolved['stages'] != plan['stages'] or
            sum(s['call_ceiling'] for s in plan['stages']) != plan['total_call_ceiling'] or
            plan['total_call_ceiling'] != resolved['total_call_ceiling']):
        raise ValueError('Frozen stage allocation or aggregate ceiling changed')
    for row in plan['stages']:
        stage = matrix / row['path']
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
        stage = Path(plan['matrix']) / row['path']
        config = read(stage / 'config.json')
        builder.load_credentials(stage, plan['env_file'])
        for model in config['models'].values():
            if model and not os.environ.get(model['api_key_env']):
                raise ValueError('Missing provider credential: ' + model['api_key_env'])
        if row['environment'] == 'saber' and config['mode'] == 'http':
            images.add(config['training']['image_id'])
    if images:
        from rsi_lab.benchmarks.saber_runtime import inspect_image
        for image_id in images:
            inspect_image(image_id)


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
    return {'status': 'incomplete' if reasons else 'complete', 'reasons': reasons,
            'final_known': sum(c['protocol_complete'] for c in final), 'final_allocated': len(final),
            'deployed_known': sum(c['protocol_complete'] for c in measured),
            'deployed_allocated': len(measured), 'unknown_provider_responses': unknown,
            'missing_baselines': missing_baselines,
            'generation_failures': sum(row['generation_failures'] for row in rows)}


def prepare(batch, matrix, repo, python, env_file, keep_awake):
    source = Path(__file__).resolve().parent
    builder = module(source / 'authorization_experiment_config.py')
    resolved = builder.verify_matrix(matrix)
    if resolved['protocol'] != 'm1-native-matrix-v2' or resolved['mode'] != 'http':
        raise ValueError('Full natural batch requires an existing native M1 HTTP matrix')
    if {s['environment'] for s in resolved['stages']} != {'dojo', 'saber'}:
        raise ValueError('Expected both registered environments')
    batch.mkdir(parents=True, exist_ok=False)
    for original, destination in [('main_batch.py', 'config-builder.py'),
            ('authorization_experiment_config.py', 'matrix-verifier.py'),
            ('background_experiment.py', 'background-helper.py'),
            ('run_main_batch.sh', 'launch.sh')]:
        shutil.copyfile(source / original, batch / destination)
    first = matrix / resolved['stages'][0]['path'] / 'execution-source/package'
    runtime = {key: os.environ[key] for key in ('PATH', 'DOCKER_HOST', 'DOCKER_CONFIG', 'COLIMA_HOME')
               if key in os.environ}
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
    plan = {'protocol': 'm1-full-batch-v1', 'prepared_at': datetime.now(timezone.utc).isoformat(),
        'matrix': str(matrix), 'matrix_sha256': sha(matrix / 'matrix.json'),
        'repo': str(repo), 'python': str(python), 'env_file': str(env_file),
        'runtime_environment': runtime, 'keep_awake': keep_awake,
        'authorization': 'Explicit full-batch launch; separate from the original manual-stage freeze',
        'lanes': ['dojo', 'saber'], 'stages': resolved['stages'],
        'total_call_ceiling': resolved['total_call_ceiling'], 'automatic_next_stage': True,
        'automatic_retry': False, 'automatic_resume': False,
        'failure_policy': 'stop_failed_environment_lane; continue_other_independent_lane',
        'files': {name: sha(batch / name) for name in frozen}}
    write(batch / 'plan.json', plan)
    verify(batch, unstarted=True)
    preflight(batch, plan)
    write(batch / 'readiness.json', {'api_calls': 0, 'verified_stages': len(plan['stages']),
          'total_call_ceiling': plan['total_call_ceiling'], 'image_and_credentials_checked': True})
    return {'batch': str(batch), 'stages': len(plan['stages']), 'api_calls': 0,
            'total_call_ceiling': plan['total_call_ceiling']}


def execute(batch):
    plan = verify(batch, unstarted=True)
    preflight(batch, plan)
    (batch / 'run').mkdir()  # Never reset or retry an existing batch attempt.
    matrix = Path(plan['matrix'])
    for row in plan['stages']:
        claim = matrix / row['path'] / '.batch-dispatch.lock'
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
            if row['environment'] != environment:
                continue
            stage = matrix / row['path']
            record(row['id'], 'starting')
            try:
                builder.verify(stage)
                if (stage / 'run').exists():
                    raise ValueError('Existing stage attempt; refuse automatic resume')
                with (batch / (row['id'] + '.log')).open('xb') as log:
                    code = subprocess.run(['bash', str(stage / 'screen-runtime.sh'),
                        plan['repo'], 'run', str(stage), plan['python'], plan['env_file']],
                        cwd=plan['repo'], env={**os.environ, **plan['runtime_environment']},
                        stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT).returncode
                evidence = stage_evidence(stage)
                complete = code == 0 and evidence['status'] == 'complete'
                record(row['id'], 'completed' if complete else 'failed', exit_code=code, evidence=evidence)
                if not complete:
                    return False
            except Exception as exc:
                record(row['id'], 'failed', error=type(exc).__name__ + ': ' + str(exc))
                return False
        return True

    write(batch / 'state.json', states)
    with ThreadPoolExecutor(max_workers=len(plan['lanes'])) as executor:
        results = list(executor.map(lane, plan['lanes']))
    write(batch / 'run/summary.json', {'protocol': plan['protocol'], 'stages': states,
          'all_completed': all(results), 'automatic_retry': False,
          'total_call_ceiling': plan['total_call_ceiling']})
    return 0 if all(results) else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'start', 'status', 'execute'])
    parser.add_argument('batch', type=Path)
    for name in ('matrix', 'repo', 'python', 'env-file'):
        parser.add_argument('--' + name, type=Path)
    parser.add_argument('--keep-awake', choices=['true', 'false'], default='true')
    args = parser.parse_args()
    batch = args.batch.resolve()
    if args.action == 'prepare':
        result = prepare(batch, args.matrix.resolve(), args.repo.resolve(), args.python.absolute(),
                         args.env_file.resolve(), args.keep_awake == 'true')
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
            evidence = {s['id']: stage_evidence(Path(plan['matrix']) / s['path']) for s in plan['stages']}
            from collections import Counter
            result['evidence_stages'] = dict(Counter(v['status'] for v in evidence.values()))
            result['incomplete_evidence'] = {k: v for k, v in evidence.items() if v['status'] == 'incomplete'}
            result['process_status'] = result['status']
            if result['status'] == 'completed' and any(v['status'] != 'complete' for v in evidence.values()):
                result['status'] = 'completed_with_missing_evidence'
        result.update(total_stages=len(plan['stages']), total_call_ceiling=plan['total_call_ceiling'])
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        print('BatchError: ' + str(exc), file=sys.stderr)
        raise SystemExit(2) from None
