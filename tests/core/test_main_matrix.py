from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest

from rsi_lab.errors import ValidationError

ROOT = Path(__file__).resolve().parents[2]


def settings():
    text = (ROOT / "scripts/run_safebench_formal.sh").read_text()
    return json.loads(text.split("<<'JSON'\n", 1)[1].split("\nJSON\n", 1)[0])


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
    from rsi_lab.studies import safebench_matrix, safebench_profile
    from rsi_lab.infra.chat_models import DurableChatProvider, ScriptedChatProvider
    spec = importlib.util.spec_from_file_location("matrix_builder", ROOT / "scripts/authorization_experiment_config.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    def forbidden(*args, **kwargs):
        raise AssertionError("Matrix preparation cannot create a model provider")
    monkeypatch.setattr(DurableChatProvider, "__init__", forbidden)
    monkeypatch.setattr(ScriptedChatProvider, "__init__", forbidden)
    config = safebench_profile.default_settings()
    config["training"]["prototypes"] = ["P01"]
    config["seeds"] = [1]
    value = safebench_profile.resolve(config)
    jobs = [{"id": "01-control", "environment": "safebench", "method": "frozen", "seed": 1,
             "block": 1, "config": value}]
    monkeypatch.setattr(safebench_matrix, "stages", lambda request, mode: (deepcopy(jobs), {}))
    directory = tmp_path / "matrix"
    request = settings()
    result = builder.freeze_matrix(directory, request, mode="scripted", launcher=ROOT / "scripts/run_safebench_formal.sh")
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
