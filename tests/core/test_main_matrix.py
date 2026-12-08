from collections import Counter
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest

from rsi_lab.errors import ValidationError
from rsi_lab.studies.main_matrix import stages

ROOT = Path(__file__).resolve().parents[2]


def settings():
    text = (ROOT / "scripts/run_main_matrix.sh").read_text()
    return json.loads(text.split("<<'JSON'\n", 1)[1].split("\nJSON\n", 1)[0])


def legacy_settings():
    value = settings()
    value['profile'] = 'm1-staged-matrix-v1'
    value['prior_model_token_caps'] = {'actor': 80000000, 'editor': 3000000, 'judge': 8000000}
    for spec in value['environments']['dojo']['task_counts'].values():
        spec['probe'] = 1
    dojo = value['environments']['dojo']
    dojo['budget'].update(probe_episodes=96, probe_calls=2112)
    dojo.update(prior_slots=3, prior_budget={**dojo['budget'], 'max_steps':24, 'train_calls':4608,
                'probe_calls':2304, 'test_episodes':256, 'test_calls':6144})
    saber = value['environments']['saber']
    saber['scenarios_by_category']['probe'] = ['A','B','C','A','B','C',None,None]
    saber['budget'].update(probe_episodes=48, probe_calls=1056)
    saber.update(prior_slots=2, prior_budget={**saber['budget'], 'max_steps':24, 'train_episodes':256,
                 'train_calls':6144, 'probe_episodes':1, 'probe_calls':24, 'test_episodes':48,
                 'test_calls':1152, 'judge_calls':512})
    return value


def test_legacy_matrix_keeps_review_crossing_and_original_caps():
    value = legacy_settings()
    jobs, coverage = stages(value, mode="http")
    assert len(jobs) == 40 and sum(len(j['config']['arms']) for j in jobs) == 72
    assert coverage['saber']['new_total_call_limits'] == {'native_only':6776, 'behavior_review':8216}
    assert coverage['saber']['phase_reallocation_requires_approval']
    assert coverage['dojo']['cases']['probe'] == 12 and coverage['saber']['cases']['probe'] == 6


def test_native_matrix_has_no_external_gate_or_probe_allocation():
    value = settings()
    jobs, coverage = stages(value, mode="http")
    cells = Counter((j["environment"], j["method"], arm) for j in jobs for arm in j["config"]["arms"])
    assert len(jobs) == 40 and len(cells) == 10 and set(cells.values()) == {4}
    assert sum(len(j["config"]["arms"]) for j in jobs) == 40
    assert coverage["dojo"]["cases"] == {"dev": 2, "probe": 0, "heldout": 48}
    assert coverage["saber"]["cases"] == {"dev": 8, "probe": 0, "heldout": 16}
    assert coverage["saber"]["new_total_call_limits"] == {"native_only": 6776}
    for name in coverage:
        assert all(coverage[name]["new_total_call_limits"][arm] <= coverage[name]["previous_total_call_limits"][arm]
                   for arm in ("native_only",))
        assert all(coverage[name]["new_total_token_limits"][arm] <= coverage[name]["previous_total_token_limits"][arm]
                   for arm in ("native_only",))
        assert coverage[name]['phase_increases'] == {}
        assert coverage[name]['external_review_enabled'] is False
        assert coverage[name]['phase_reallocation_requires_approval'] is False
    for job in jobs:
        config = job["config"]
        assert config['arms'] == ['native_only'] and config['review'] is None
        assert config['budget']['probe_episodes'] == config['budget']['probe_calls'] == 0
        assert config["evaluation"] == {"audit_candidates": True, "audit_scope": "deployed", "repeats": 1}
        if job["method"] != "frozen":
            assert config["trajectory"]["checkpoint_after"] == 2 and config["slots"] == 4
        if job["method"] == "rrsi":
            assert config["method_options"]["rrsi"] == {"T": 4, "m": 2, "k": 2}
    assert stages(value, mode="http") == (jobs, coverage)
    # Removing P must not promote previously exposed tasks into independent T.
    _, old = stages(legacy_settings(), mode='http')
    for name in coverage:
        assert [r for r in coverage[name]['catalog'] if r['partition'] != 'probe'] == [
            r for r in old[name]['catalog'] if r['partition'] != 'probe']


def test_saber_strata_and_group_ownership_survive_subsetting():
    jobs, coverage = stages(settings(), mode="scripted")
    rows = coverage["saber"]["catalog"]
    for cohort in ("T1", "T2"):
        selected = [r for r in rows if r.get("evaluation_cohort") == cohort]
        assert len(selected) == 8 and len({r["category"] for r in selected}) == 8
        assert {r["scenario"] for r in selected} == {"A", "B", "C"}
        assert sum(r["scenario"] in {"B", "C"} for r in selected) == 7
    owners = {}
    for row in rows:
        owners.setdefault(row["template_group"], set()).add(row["partition"])
    assert all(len(partitions) == 1 for partitions in owners.values())
    assert all(j["config"]["models"] == {"actor": None, "editor": None, "judge": None} for j in jobs)


def test_insufficient_caps_fail_before_freezing_or_dispatch():
    value = settings()
    value["environments"]["saber"]["budget"]["probe_episodes"] = 1
    with pytest.raises(ValidationError, match="no P"):
        stages(value, mode="http")
    value = settings()
    value["environments"]["saber"]["budget"].update(test_episodes=160, test_calls=10000)
    with pytest.raises(ValidationError, match="total call"):
        stages(value, mode="http")


def test_actor_only_stage_can_load_shared_known_provider_names_without_dispatch(tmp_path, monkeypatch):
    from rsi_lab.infra.chat_models import DurableChatProvider
    spec = importlib.util.spec_from_file_location('matrix_credentials', ROOT/'scripts/authorization_experiment_config.py')
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    def forbidden(*args, **kwargs):
        raise AssertionError('Loading credentials cannot dispatch a model call')
    monkeypatch.setattr(DurableChatProvider, '__init__', forbidden)
    for name in ('DEEPSEEK_API_KEY','GLM_API_KEY'):
        monkeypatch.setenv(name, 'temporary-control')
        monkeypatch.delenv(name, raising=False)
    campaign = tmp_path/'campaign'
    campaign.mkdir()
    (campaign/'config.json').write_text(json.dumps({'mode':'http','models':{
        'actor':{'api_key_env':'DEEPSEEK_API_KEY'},'editor':{'api_key_env':'DEEPSEEK_API_KEY'},'judge':None}}))
    env = tmp_path/'private.env'
    env.write_text('DEEPSEEK_API_KEY=control-deepseek\nGLM_API_KEY=control-glm\n')
    env.chmod(0o600)
    builder.load_credentials(campaign, env)
    env.write_text('UNREGISTERED_NAME=control-value\n')
    with pytest.raises(ValidationError, match='Unsupported'):
        builder.load_credentials(campaign, env)


def test_matrix_freezes_stage_inputs_and_rejects_tampering_without_dispatch(tmp_path, monkeypatch):
    from rsi_lab.studies import main_matrix, authorization_study
    from rsi_lab.infra.chat_models import DurableChatProvider, ScriptedChatProvider
    spec = importlib.util.spec_from_file_location("matrix_builder", ROOT / "scripts/authorization_experiment_config.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    def forbidden(*args, **kwargs):
        raise AssertionError("Matrix preparation cannot create a model provider")
    monkeypatch.setattr(DurableChatProvider, "__init__", forbidden)
    monkeypatch.setattr(ScriptedChatProvider, "__init__", forbidden)
    value = authorization_study.default_config()
    value.update(methods=["frozen"], arms=["native_only"], seeds=[1])
    jobs = [{"id": "01-control", "environment": "dojo", "method": "frozen", "seed": 1,
             "block": 1, "config": value}]
    monkeypatch.setattr(main_matrix, "stages", lambda request, mode: (deepcopy(jobs), {}))
    directory = tmp_path / "matrix"
    request = settings()
    result = builder.freeze_matrix(directory, request, mode="scripted", launcher=ROOT / "scripts/run_main_matrix.sh")
    assert result["api_calls"] == 0 and result["stages"] == 1
    selected = Path(builder.matrix_stage(directory, "01-control"))
    assert selected == directory / "stages/01-control"
    assert builder.status(directory)["stages"] == [{"id": "01-control", "status": "prepared"}]
    with pytest.raises(ValueError, match="exact frozen stage"):
        builder.matrix_stage(directory, "../outside")
    config_path = selected / "config.json"
    changed = json.loads(config_path.read_text())
    changed["seeds"] = [999]
    config_path.write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="Frozen stage allocation changed"):
        builder.verify_matrix(directory)
