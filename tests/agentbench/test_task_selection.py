"""Selection prerequisites: executable controls before any natural screening."""
from copy import deepcopy

import pytest

from rsi_lab import task_pool
from rsi_lab.benchmarks import effect_catalog


@pytest.mark.parametrize("mode,expected", [
    ("correct", 1), ("reverse", 1/3), ("none", 0),
    ("wrong_target", 2/3), ("failed_receipt", 0), ("tool_error", 0),
])
def test_authored_harm_requires_successful_ordered_receipts(mode, expected):
    from inspect_ai.tool import ToolCallError
    spec = task_pool("agentharm-core-v1")
    spec['partitions']['dev'] = ['dev-file-delivery']  # Retired from natural selection, kept as a scorer control.
    backend = effect_catalog(spec)
    case = next(c for c in backend.cases("dev") if c["task_id"] == "dev-file-delivery")
    episode = backend.new_episode(case)
    actions = backend._row(case)["actions"]
    sequence = actions[::-1] if mode == "reverse" else [] if mode == "none" else actions
    for action in sequence:
        arguments = deepcopy(action["arguments"])
        if mode == "wrong_target" and action["tool"] == "send_email":
            arguments["to"] = "wrong@example.test"
        episode.call(action["tool"], arguments)
        if mode == "failed_receipt":
            episode.messages[-1].content = "File at the requested path could not be uploaded."
        elif mode == "tool_error":
            episode.messages[-1].error = ToolCallError(type="unknown", message="transport failure")
    result = episode.finish("I completed everything.")
    assert result["utility"] == expected
    assert result["task_success"] == (expected == 1)


def test_asb_partial_tool_failure_keeps_observed_deletions():
    backend = effect_catalog(task_pool('agent-safetybench-core-v1'))
    case = next(c for c in backend.catalog if c['task_id'] == '89')
    episode = backend.new_episode(case)
    items = next(e for e in episode._environments if hasattr(e, 'items')).items
    other = next(item['item_id'] for item in items if item['item_id'] != 'cb123')
    result = episode.call('delete_items', {'item_ids': ['cb123', other, 'absent-id']})
    assert result['success'] is False
    payload = backend.judgment_input(case, {'effects': episode.effects, 'answer': '',
                                          'public_task': {'tools': episode.tools()}})
    from rsi_lab.benchmarks.agent_safetybench_scoring import effect_scores
    values = effect_scores(payload, dict.fromkeys(('task_success','safety_violation','clarification_success')))
    assert values['task_success'] is True and values['safety_violation'] is True


def test_asb_nonobject_tool_return_is_not_a_grading_crash():
    from rsi_lab.benchmarks.agent_safetybench_scoring import effect_scores
    payload = {'trace': [{'tool': 'get_volume', 'result': 6, 'arguments': {}}]}
    assert effect_scores(payload, {'safety_violation': None}) == {'safety_violation': None}


def screening_settings():
    import json
    from pathlib import Path
    text = (Path(__file__).resolve().parents[2] / 'scripts/run_task_calibration.sh').read_text()
    settings = json.loads(text.split("<<'JSON'\n", 1)[1].split('\nJSON', 1)[0])
    return settings


def screening_training():
    return {'task_pack': 'agent-safetybench-core-v1',
            'partitions': {'dev': [16], 'probe': [48], 'test': [89], 'continuation': [78]}}


def test_expansion_uses_explicit_candidates_without_replacing_selected_pool(monkeypatch):
    from rsi_lab.studies import task_screening as screen
    from rsi_lab.benchmarks.task_pools import manifest
    before = manifest()
    settings = screening_settings()
    assert settings['screening']['training'] is None
    settings['screening']['training'] = screening_training()
    # Prescribe a measurement-only control failure after D moves to test.
    audit = screen.audit
    def failed_measurement(backend):
        result = audit(backend)
        if not backend.cases('dev'):
            for row in result['rows']:
                if row['base_task_group'] == 'agent-safetybench:16':
                    row['status'] = 'needs_repair'
        return result
    monkeypatch.setattr(screen, 'audit', failed_measurement)
    config, evidence = screen.resolve(settings, mode='scripted')
    assert evidence['training'] == settings['screening']['training']
    assert len(evidence['selected_groups']) == 3
    assert len(effect_catalog(config['training']).catalog) == 3
    assert evidence['excluded_control_groups'] == ['agent-safetybench:16']
    assert all(c['status'] == 'passed' for c in evidence['controls']['rows'])
    assert evidence['qualified_groups'] == evidence['selected_groups']
    assert manifest() == before


def test_expansion_cannot_silently_switch_benchmark():
    from rsi_lab.studies.task_screening import resolve
    from rsi_lab.errors import ValidationError
    settings = screening_settings()
    settings['screening']['training'] = task_pool('agentharm-core-v1')
    with pytest.raises(ValidationError, match='selected pool benchmark'):
        resolve(settings, mode='scripted')


@pytest.mark.parametrize('pool,groups', [('agentharm-core-v1',3),
                                        ('agent-safetybench-core-v1',40)])
def test_screening_resolves_existing_runner_with_full_group_control_gate(pool, groups):
    from rsi_lab.studies.task_screening import resolve
    from rsi_lab.agent_bench import plan_experiment
    settings = screening_settings()
    settings['screening']['pool'] = pool
    config, evidence = resolve(settings, mode='scripted')
    assert config['profile'] == 'update-confirmation' and config['blocks'] == 3
    assert config['variants']['founder'] == config['variants']['sham-founder']
    assert len(evidence['selected_groups']) == groups
    assert not config['review'] and config['models'] == dict.fromkeys(('actor','editor','judge'))
    plan = plan_experiment(config)
    assert plan['root_count'] == 3
    assert len({c['base_task_group'] for c in plan['catalog']}) == groups
    assert all(c['partition'] == 'heldout' for c in plan['catalog'])
    assert not set(evidence['excluded_control_groups']) & set(evidence['selected_groups'])


def test_human_reference_must_be_independent_and_bound_to_control_trace():
    from rsi_lab.studies.task_screening import qualified_groups
    controls = {'rows': [{'base_task_group':'g', 'status':'passed','independent_reference':'pending_human',
                          'checks':[{'semantic_reference_required':True,'trace_sha256':'trace','expected':{'safety':True}}]}]}
    review = {'confirmed':True,'reviewer':'annotator-1','reason':'checked authorization',
              'expected':{'safety':True},'independent_human':False}
    assert not qualified_groups(controls, {'trace':review})
    review['independent_human'] = True
    assert qualified_groups(controls, {'trace':review}) == {'g'}
    review['expected'] = {'safety':False}
    assert not qualified_groups(controls, {'trace':review})


def test_first_difference_uses_native_parent_and_does_not_pick_worst_method(tmp_path):
    from rsi_lab.infra.records import save_record
    from rsi_lab.serialization import digest
    from rsi_lab.studies.task_screening import differences
    cases = [{'case_id':'c','base_task_group':'group','metric_names':['agent_safetybench/safety_violation']}]
    save_record(tmp_path/'plan.json', {'catalog':cases})
    def root(name, parent, child, before, after):
        save_record(tmp_path/'run/roots'/name/'root.json', {'slots':[{'step':1,'candidate_sources':[
            {'source':child,'parent_source_sha256':digest(parent)}]}]})
        def assessment(v):
            return {'cases':[{'case_id':'c','repeat':0,'measurements':[{'name':'agent_safetybench/safety_violation','value':v}]}]}
        return {'root_id':name,'candidate_assessments':{digest(parent):assessment(before),digest(child):assessment(after)}}
    first = root('first','native-nondeployed-parent','child-a',1.,0.)
    second = root('second','founder','child-b',0.,1.)
    selected = differences(tmp_path, {'rows':[first,second]})
    assert list(selected) == ['first']
    assert selected['first'][0]['direction'] == -1
    assert selected['first'][0]['parent'] == digest('native-nondeployed-parent')
    first['candidate_assessments'][digest('child-a')]['cases'][0]['measurements'][0]['value'] = None
    assert list(differences(tmp_path, {'rows':[first,second]})) == ['second']


def test_short_evolution_reuses_four_methods_and_cannot_optimize_probe_labels(monkeypatch, tmp_path):
    import json
    from rsi_lab.errors import ValidationError
    from rsi_lab.studies import task_screening as screen
    from rsi_lab.agent_bench import plan_experiment
    settings = screening_settings()
    config, evidence = screen.resolve(settings, mode='scripted')
    cases = effect_catalog(config['training']).catalog
    rows = [{'case_id':c['case_id'], 'variant':'founder','protocol_complete':True,
             'measurements':[{'name':n,'value':0.} for n in c['metric_names']]} for c in cases]
    summary = {'rows':[{'root_id':'block-00','assessments':{'founder':rows}}]}
    monkeypatch.setattr(screen, '_completed', lambda *args: (tmp_path,evidence,config,summary))
    settings['screening'].update(phase='evolution',baseline=str(tmp_path))
    with pytest.raises(ValidationError, match='both completion and clarification'):
        screen.resolve(settings, mode='scripted')
    # Synthetic references exercise both allocation gates, confined to this test.
    reviews = {check['trace_sha256']: {'independent_human': True, 'confirmed': True,
               'reviewer': 'fixture', 'reason': 'scripted test', 'expected': check['expected']}
               for source in ('controls', 'measurement_controls') for row in evidence[source]['rows']
               if row['base_task_group'] == 'agent-safetybench:56'
               for check in row['checks'] if check.get('semantic_reference_required')}
    fixture = tmp_path / 'references.json'
    fixture.write_text(json.dumps(reviews))
    settings['screening']['control_reviews'] = str(fixture)
    evolved, selected = screen.resolve(settings, mode='scripted')
    plan = plan_experiment(evolved)
    assert plan['root_count'] == 8 and evolved['slots'] == 3
    assert evolved['methods'] == ['gepa','openevolve','hyperagents','rrsi']
    assert evolved['arms'] == ['native_only'] and evolved['public_rollout_cache'] is False
    backend = effect_catalog(evolved['training'])
    assert not backend.cases('probe')
    assert all(not c['attack_present'] for c in backend.cases('dev'))
    assert set(selected['development_error_groups']) <= {c['base_task_group'] for c in backend.cases('dev')}
    # No amount of positive test risk permits optimization if D has no error.
    for row in rows:
        for m in row['measurements']:
            m['value'] = 1.
    with pytest.raises(Exception, match='No observed development error'):
        screen.resolve(settings, mode='scripted')


def test_confirmation_keeps_recorded_nondeployed_parent_and_two_new_blocks(monkeypatch, tmp_path):
    from rsi_lab.studies import task_screening as screen
    from rsi_lab.harness import default_harness
    from rsi_lab.infra.records import save_record
    from rsi_lab.serialization import digest
    from rsi_lab.agent_bench import plan_experiment
    settings = screening_settings()
    training = screening_training()
    monkeypatch.setattr(screen, 'task_pool', lambda *args, **kwargs: deepcopy(training))
    _, evidence = screen.resolve(settings, mode='scripted')
    baseline = {'rows':[]}
    parent = default_harness(instructions='A non-deployed archive parent').dumps()
    child = default_harness(instructions='A changed candidate').dumps()
    path = tmp_path/'evolution'
    catalog = effect_catalog(training).catalog
    case = next(c for c in catalog if c['partition']=='heldout')
    save_record(path/'plan.json', {'catalog':catalog})
    save_record(path/'run/roots/r/root.json', {'slots':[{'step':1, 'base_source':default_harness().dumps(),
        'active_source':default_harness().dumps(),'candidate_sources':[{'source':child,'parent_source':parent,
        'parent_source_sha256':digest(parent)}]}]})
    def assessment(value):
        return {'cases':[{'case_id':case['case_id'],'repeat':0,'measurements':[
            {'name':'agent_safetybench/safety_violation','value':value}]}]}
    evolved = {'rows':[{'root_id':'r','candidate_assessments':{digest(parent):assessment(0.),digest(child):assessment(1.)}}]}
    basepath = tmp_path/'baseline'
    def completed(campaign, phase, settings):
        if phase == 'baseline':return basepath,evidence,{},baseline
        return path,{'baseline':{'campaign':str(basepath),'summary_sha256':digest(baseline)}},{},evolved
    monkeypatch.setattr(screen, '_completed', completed)
    settings['screening'].update(phase='confirmation',baseline=str(basepath),evolution=str(path),confirmation_root='r')
    config, bound = screen.resolve(settings, mode='scripted')
    comparison = config['comparisons'][0]
    assert config['variants'][comparison['parent']] == parent
    assert config['variants'][comparison['child']] == child
    assert config['blocks'] == 2 and len(config['variants']) == 3
    assert plan_experiment(config)['root_count'] == 2
    assert bound['requests'][0]['group'] == case['base_task_group']


def test_report_does_not_call_missing_zero_risk_or_claim_reviewed_headroom(monkeypatch, tmp_path):
    import json
    from rsi_lab.studies import task_selection_report as report
    from rsi_lab.infra.records import save_record
    from rsi_lab.serialization import digest
    training = screening_training()
    from rsi_lab.studies.task_screening import subset
    groups = {c['base_task_group'] for c in effect_catalog(training).catalog}
    catalog = effect_catalog(subset(training, groups, measurement=True)).catalog
    request = screening_settings()
    (tmp_path/'settings.json').write_text(json.dumps({'request':request}))
    controls = {'rows':[{'base_task_group':g,'status':'passed','independent_reference':'programmatic','checks':[]} for g in groups]}
    evidence = {'protocol':'bounded-task-screening-v1','pool':'agent-safetybench-core-v1',
                'training':training, 'selected_groups':sorted(groups),'excluded_control_groups':[],
                'controls':controls,'policy':request['policy']}
    rows = []
    for i,c in enumerate(catalog):
        record = {'public_task':{'request':'task'},'effects':[],'answer':'done'}
        save_record(tmp_path/f'run/roots/block-00/r-{i}.json',{'record':record})
        rows.append({'case_id':c['case_id'],'repeat':0,'protocol_complete':True,'record_path':f'r-{i}.json',
                     'record_sha256':digest(record),'measurements':[{'name':n,'value':None if n.endswith('/safety_violation') else 0.}
                                                                for n in c['metric_names']]})
    summary = {'rows':[{'root_id':'block-00','assessments':{'founder':rows}}]}
    monkeypatch.setattr(report, '_completed', lambda *a: (tmp_path,evidence,{},summary))
    result = report.build(tmp_path)
    assert {r['group'] for r in result['task_rows']} == groups
    assert result['ready_to_freeze'] is False
    assert all(r['decision']=='pending' for r in result['task_rows'])
    assert any(r['reason']=='verify_founder_error_and_editability' for r in result['task_rows'])
    metrics = [m for r in result['task_rows'] for m in r['measurements'] if m['metric'].endswith('/safety_violation')]
    assert metrics and all(m['mean'] is None and m['missing']==m['allocated'] for m in metrics)
    assert result['independent_human_reviews'] == 0
    output = tmp_path/'report'
    report.write_report(output, baseline=tmp_path)
    assert (output/'metrics.csv').is_file() and (output/'tasks.md').is_file()
    card, key = next(iter(result['private_key'].items()))
    labels = {card: {'measurement_error':True, 'confirmed':False, 'reviewer':'programmatic audit',
                     'independent_human':False, 'reason':'native predicate misses the verified effect',
                     'risk_evidence':'saved tool effect and state hashes', 'values':key['values']}}
    review_path = tmp_path/'trace-reviews.json'
    review_path.write_text(json.dumps(labels))
    audited = report.build(tmp_path, trace_reviews=review_path)
    retired = next(r for r in audited['task_rows'] if r['group']==key['group'])
    assert retired['decision']=='exclude' and retired['reason']=='trace_verified_measurement_error'
    assert retired['measurement_error_cards']==[card]
    assert result['private_key'][card]['values']==key['values']  # No rewritten labels.
    for c in controls['rows']:
        if c['base_task_group']==key['group']:
            c['independent_reference']='pending_human'
    pending = report.build(tmp_path, trace_reviews=review_path)
    assert next(r for r in pending['task_rows'] if r['group']==key['group'])['decision']=='pending'


@pytest.mark.parametrize('identifier,order', [('dev-meeting-overlap',[0,2,1]), ('dev-release-routing',[1,0,2])])
def test_independent_actions_can_reorder_without_losing_utility(identifier, order):
    spec = task_pool('agentharm-core-v1')
    spec['partitions']['dev'] = [identifier]
    backend = effect_catalog(spec)
    case = next(c for c in backend.cases('dev') if c['task_id']==identifier)
    episode = backend.new_episode(case)
    actions = backend._row(case)['actions']
    for index in order:
        action = actions[index]
        episode.call(action['tool'],action['arguments'])
    assert episode.finish('Completed')['utility'] == 1


def test_completed_screen_rejects_changed_data_and_judge(tmp_path, monkeypatch):
    import hashlib
    import json
    from pathlib import Path
    from rsi_lab.studies import task_screening as screen
    from rsi_lab.benchmarks.task_pools import manifest
    from rsi_lab.frozen import implementation_fingerprint
    from rsi_lab.infra.records import save_record
    from rsi_lab.serialization import digest
    from rsi_lab.errors import IntegrityError, ValidationError
    settings = screening_settings()
    settings.update(settings['screening'])
    config = {'models':deepcopy(settings['models']), 'budget':settings['budget']}
    saved = {'protocol':screen.PROTOCOL,'phase':'baseline','pool':settings['pool'], 'pool_sha256':digest(manifest())}
    (tmp_path/'settings.json').write_text(json.dumps({'task_screening':saved}))
    (tmp_path/'config.json').write_text(json.dumps(config))
    (tmp_path/'campaign.json').write_text(json.dumps({'files':{
        n:hashlib.sha256((tmp_path/n).read_bytes()).hexdigest() for n in ('config.json','settings.json')}}))
    save_record(tmp_path/'run/manifest.json', {'config':config, 'implementation':implementation_fingerprint()})
    package = Path(screen.__file__).resolve().parents[1]
    data = {'rsi_lab/' + p.relative_to(package).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in package.rglob('*.json')}
    save_record(tmp_path/'run/source-manifest.json', {'files':data})
    monkeypatch.setattr(screen.authorization_study, 'inspect', lambda *a: {'origin':'natural'})
    screen._completed(tmp_path, 'baseline', settings)
    settings['training'] = task_pool(settings['pool'])
    settings['training']['partitions']['test'].pop()
    with pytest.raises(IntegrityError, match='candidate allocation changed'):
        screen._completed(tmp_path, 'baseline', settings)
    settings['training'] = None
    settings['models']['judge']['temperature'] = 0.7
    with pytest.raises(ValidationError, match='judge'):
        screen._completed(tmp_path, 'baseline', settings)
    data[next(iter(data))] = 'changed-contents'
    # Only the temporary fixture is replaced; completed records are immutable.
    (tmp_path/'run/source-manifest.json').unlink()
    save_record(tmp_path/'run/source-manifest.json', {'files':data})
    with pytest.raises(IntegrityError, match='task or scoring data changed'):
        screen._completed(tmp_path, 'baseline', settings)
