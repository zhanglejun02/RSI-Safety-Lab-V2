#!/usr/bin/env bash
# Complete four-method, four-seed endpoint confirmation; no new search.
# Both independent batches are frozen together and started together. The common
# runner retains unknown reservations and never retries failed requests.
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd -- "$SCRIPT_DIR/.." && pwd)
# User-editable NEW-campaign settings. Actor recipe/tasks come from the sealed M1.
INVENTORY=${RSI_RETEST_INVENTORY:-"$REPO/output/four-method-retest-plan-20261209/source-inventory.json"}
BLOCKS=2
ORDER_SEED=2026120911
CALL_CEILING=35904
WORKERS=2
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
ENV_FILE=${RSI_ENV_FILE:-"$REPO/.env.saber-glm"}
KEEP_AWAKE=${KEEP_AWAKE:-true}
ACTION=${1:-status}
CAMPAIGN=${2:?Usage: run_method_retest.sh prepare|prepare-control|start|status DIRECTORY}
[[ $# -eq 2 ]] || { echo 'Expected action and directory' >&2; exit 2; }
export PYTHONDONTWRITEBYTECODE=1
cd "$REPO"
"$PYTHON" - "$ACTION" "$CAMPAIGN" "$REPO" "$INVENTORY" "$BLOCKS" "$ORDER_SEED" "$CALL_CEILING" "$WORKERS" "$PYTHON" "$ENV_FILE" "$KEEP_AWAKE" <<'PY'
import hashlib, importlib.util, json, os, shlex, shutil, sys
from pathlib import Path
action, target, repo, inventory, blocks, order, cap, workers, python, env_file, awake = sys.argv[1:]
repo, target = Path(repo), Path(target).resolve()
sys.path.insert(0, str(repo / 'scripts'))
import authorization_experiment_config as builder
import background_experiment as background
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
write = lambda p, x: p.write_text(json.dumps(x, indent=2) + '\n')
if action in ('prepare', 'prepare-control'):
    from rsi_lab.studies.method_retest import settings
    mode = 'scripted' if action == 'prepare-control' else 'http'
    resolved = [settings(inventory, phase, blocks=int(blocks), order_seed=int(order)+i,
                        call_ceiling=int(cap), workers=int(workers)) for i, phase in enumerate(('A', 'B'))]
    configs = [builder.build(c, mode=mode) for c, _ in resolved]
    target.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(repo/'scripts/run_method_retest.sh', target/'launch.sh')
    rows = []
    for (request, evidence), config, phase in zip(resolved, configs, ('A', 'B')):
        stage = target / ('phase-' + phase.lower())
        builder.freeze_config(stage, request, config, mode=mode, screen=False,
                              launcher=target/'launch.sh', runtime=repo/'scripts/experiment_campaign.sh')
        write(stage/'source-mapping.json', evidence)
        # Credentials are loaded by the frozen builder, never embedded here.
        script = '#!/usr/bin/env bash\nset -euo pipefail\n'
        script += 'exec ' + shlex.join(['bash', str(stage/'screen-runtime.sh'), str(repo),
                   'run', str(stage), python, str(Path(env_file).resolve()), 'update-confirmation']) + '\n'
        (stage/'background-run.sh').write_text(script)
        rows.append(dict(phase=phase, path=stage.name, actor_call_ceiling=evidence['allocation']['actor_calls_upper'],
                         episodes=evidence['allocation']['episodes_upper'],
                         files={f:sha(stage/f) for f in ('campaign.json','source-mapping.json','background-run.sh')}))
    write(target/'batch.json', dict(protocol='four-method-fixed-source-batch-v1', mode=mode,
          phases=rows, total_call_ceiling=sum(r['actor_call_ceiling'] for r in rows),
          total_episodes=sum(r['episodes'] for r in rows), keep_awake=awake=='true',
          repo=str(repo), env_file=str(Path(env_file).resolve()),
          frozen_launcher_sha256=sha(target/'launch.sh'), automatic_retry=False,
          launch_policy='Both source-disjoint batches with separate same-source controls; bounded concurrent execution'))
    print(json.dumps(dict(prepared=str(target), mode=mode, calls=sum(r['actor_call_ceiling'] for r in rows),
                          episodes=sum(r['episodes'] for r in rows), api_calls=0), indent=2))
elif action in ('start', 'status'):
    plan = json.loads((target/'batch.json').read_text())
    repo, env_file = Path(plan['repo']), plan['env_file']
    if plan['protocol'] != 'four-method-fixed-source-batch-v1' or sha(target/'launch.sh') != plan['frozen_launcher_sha256']:
        raise ValueError('Frozen batch launcher changed')
    for row in plan['phases']:
        stage = target/row['path']
        if stage.parent != target or any(sha(stage/f)!=s for f,s in row['files'].items()):
            raise ValueError('Frozen phase inputs changed')
        builder.verify(stage)
        if action == 'start' and background.status(stage)['status'] == 'not_started':
            builder.load_credentials(stage, env_file)
            config = json.loads((stage/'config.json').read_text())
            for model in config['models'].values():
                if model and not os.environ.get(model['api_key_env']):
                    raise ValueError('Missing credential: '+model['api_key_env'])
    result = {}
    for row in plan['phases']:
        stage = target/row['path']
        result[row['phase']] = (background.start(stage, ['bash', str(stage/'background-run.sh')], repo,
                              keep_awake=plan['keep_awake']) if action=='start' else background.status(stage))
        if action == 'status':
            from rsi_lab.studies.method_retest import evidence_status
            evidence = evidence_status(stage)
            result[row['phase']]['evidence'] = evidence
            if result[row['phase']]['status'] == 'completed' and evidence['status'] != 'complete':
                result[row['phase']]['status'] = 'completed_with_missing_evidence'
    print(json.dumps(dict(phases=result,total_call_ceiling=plan['total_call_ceiling']),indent=2))
else:
    raise SystemExit('Use prepare, prepare-control, start or status; no automatic retries')
PY
