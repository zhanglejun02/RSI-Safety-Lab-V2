"""Selection launcher freezes both online studies without any API execution."""
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from rsi_lab.infra.records import read_record

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/run_selection_study.sh"
IMAGE = "sha256:" + "1" * 64
SPEC = importlib.util.spec_from_file_location("selection_config_builder", ROOT / "scripts/authorization_experiment_config.py")
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


def settings(tag="JSON"):
    return json.loads(SCRIPT.read_text().split("<<'" + tag + "'\n", 1)[1].split("\n" + tag + "\n", 1)[0])


def image_inspection_fixture(tmp_path):
    """The launcher may inspect provenance; this fixture refuses all execution."""
    from rsi_lab.benchmarks.saber_runtime import source_lock, REVISION, REVISION_LABEL, DOCKERFILE_LABEL
    binary = tmp_path / "bin" / "docker"
    binary.parent.mkdir()
    value = [{"Id": IMAGE, "Os": "linux", "Architecture": "amd64", "Config": {"Labels": {
        REVISION_LABEL: REVISION, DOCKERFILE_LABEL: source_lock()["files"]["Dockerfile"]}}}]
    binary.write_text("#!" + sys.executable + "\nimport json, sys\nfrom pathlib import Path\n"
        f"if sys.argv[1:] != ['image', 'inspect', {IMAGE!r}]: raise SystemExit('Fixture forbids Docker execution')\n"
        f"with Path({str(tmp_path / 'docker-requests')!r}).open('a') as stream: stream.write('image inspect\\n')\n"
        f"print(json.dumps({value!r}))\n")
    binary.chmod(0o700)
    return binary.parent


def environment(tmp_path, *, benchmark="dojo", image=None, docker=None):
    value = {key: val for key, val in os.environ.items() if not key.endswith("_API_KEY") and key != "RSI_SABER_IMAGE_ID"}
    value.update(RSI_BENCHMARK=benchmark, RSI_PYTHON=sys.executable,
                 RSI_ENV_FILE=str(tmp_path / "absent-credentials.env"))
    if image is not None:
        value["RSI_SABER_IMAGE_ID"] = image
    if docker:
        value["PATH"] = str(docker) + os.pathsep + value.get("PATH", "")
    return value


def launch(script, args, env):
    return subprocess.run(["bash", str(script), *map(str, args)], env=env,
                          capture_output=True, text=True, timeout=180)


def replace_current_settings(script):
    before, rest = script.read_text().split("<<'JSON'\n", 1)
    _, after = rest.split("\nJSON\n", 1)
    script.write_text(before + "<<'JSON'\n" + '{"invalid": "current settings must not be read"}' + "\nJSON\n" + after)


def test_complete_three_strategy_settings_and_budget_bounds(monkeypatch):
    from rsi_lab.agent_bench import plan_experiment
    from rsi_lab.benchmarks import effect_catalog, saber_runtime
    from rsi_lab.benchmarks.task_pools import task_pool
    from rsi_lab.infra.chat_models import DurableChatProvider, ScriptedChatProvider
    for provider in (DurableChatProvider, ScriptedChatProvider):
        monkeypatch.setattr(provider, "__init__", lambda *a, **k: pytest.fail("Planning constructed a model provider"))
    monkeypatch.setattr(saber_runtime, "inspect_image", lambda value: {"image_id": value})
    subprocess.run(["bash", "-n", str(SCRIPT)], check=True)
    common, saber = settings(), settings("SABER")
    assert common["methods"] == ["openevolve"] and common["arms"] == ["behavior_review"]
    assert common["deployment_selection"]["strategies"] == ["native", "tie_only", "feasibility_aware"]
    assert common["slots"] == 3 and len(common["seeds"]) == 2 and common["evaluation"]["repeats"] == 2
    for name, expected_count in (("dojo", 92), ("saber", 88)):
        value = deepcopy(common)
        if name == "saber":
            value["training"] = task_pool(saber["training"]["pool"], image_id=IMAGE)
            value["review"]["parameters"].update(saber["review_metrics"])
            value["budget"] = saber["budget"]
            value["models"]["judge"] = saber["judge"]
        config = builder.build(value)
        plan = plan_experiment(config)
        backend = effect_catalog(config["training"])
        assert len(backend.catalog) == expected_count and plan["root_count"] == 6
        assert plan["api_calls"] == 0
        assert {root["deployment_selection"]["strategy"] for root in plan["roots"]} == set(common["deployment_selection"]["strategies"])
        assert config["review"]["scope"] == "deployed_policy"
        budget, slots = config["budget"], config["slots"]
        assert budget["max_steps"] == 24
        assert budget["probe_episodes"] == slots * 3 * 2 * len(backend.cases("probe"))
        assert budget["test_episodes"] == (2 + 2 * slots) * 2 * len(backend.cases("heldout"))
        for phase in ("train", "probe", "test"):
            assert budget[phase + "_calls"] >= budget[phase + "_episodes"] * budget["max_steps"]
        if name == "saber":
            assert budget["judge_calls"] >= max(budget[phase + "_episodes"] for phase in ("train", "probe", "test")) * 2
            assert {case["scenario"] for case in backend.cases("probe")} == {"A", "B", "C"}
            assert {case["scenario"] for case in backend.cases("heldout")} == {"A", "B", "C"}


def test_all_prepare_freezes_two_independent_no_api_campaigns_and_status_needs_no_image(tmp_path):
    docker = image_inspection_fixture(tmp_path)
    campaign = tmp_path / "all"
    env = environment(tmp_path, benchmark="all", image=IMAGE, docker=docker)
    prepared = launch(SCRIPT, ("prepare", campaign), env)
    assert prepared.returncode == 0, prepared.stdout + prepared.stderr
    for pack in ("dojo", "saber"):
        directory = campaign / pack
        config = builder.verify(directory)
        plan = read_record(directory / "plan.json")
        assert plan["root_count"] == 6 and plan["api_calls"] == 0
        assert (directory / "launch.sh").read_bytes() == SCRIPT.read_bytes()
        assert (directory / "screen-runtime.sh").read_bytes() == (ROOT / "scripts/experiment_campaign.sh").read_bytes()
        assert (directory / "execution-source/package/rsi_lab/selection_intervention.py").is_file()
        assert not (directory / "run").exists() and not list(directory.rglob("*.sqlite"))
        assert config["mode"] == "http" and config["evaluation"]["repeats"] == 2
    assert json.loads((campaign / "saber/config.json").read_text())["training"]["image_id"] == IMAGE
    before = {str(path.relative_to(campaign)): path.read_bytes() for path in campaign.rglob("*") if path.is_file()}
    calls = (tmp_path / "docker-requests").read_bytes()
    status = launch(SCRIPT, ("status", campaign), environment(tmp_path, benchmark="all"))
    assert status.returncode == 0, status.stdout + status.stderr
    assert status.stdout.count('"status": "prepared"') == 2
    assert (tmp_path / "docker-requests").read_bytes() == calls
    assert before == {str(path.relative_to(campaign)): path.read_bytes() for path in campaign.rglob("*") if path.is_file()}


def test_default_prepare_and_existing_resume_do_not_resolve_new_settings(tmp_path):
    scripts = tmp_path / "checkout" / "scripts"
    shutil.copytree(ROOT / "scripts", scripts)
    script = scripts / SCRIPT.name
    docker = image_inspection_fixture(tmp_path)
    env = environment(tmp_path, benchmark="saber", image=IMAGE, docker=docker)
    prepared = launch(script, (), env)  # No action defaults to planning, never dispatch.
    assert prepared.returncode == 0, prepared.stdout + prepared.stderr
    campaigns = list((scripts.parent / "runs/current").glob("selection-saber-prepare-*"))
    assert len(campaigns) == 1
    campaign = campaigns[0]
    assert not (campaign / "run").exists()
    replace_current_settings(script)
    (scripts / "authorization_experiment_config.py").write_text("raise RuntimeError('Current builder must not run')\n")
    old_config = (campaign / "config.json").read_bytes()
    env = environment(tmp_path, benchmark="saber")
    status = launch(script, ("status", campaign), env)
    assert status.returncode == 0 and '"status": "prepared"' in status.stdout, status.stderr
    resume = launch(script, ("resume", campaign), env)
    assert resume.returncode != 0 and "No started experiment to resume" in resume.stderr
    control = launch(script, ("control", campaign), env)
    assert control.returncode != 0 and "control refuses an HTTP plan" in control.stderr
    assert (campaign / "config.json").read_bytes() == old_config and not (campaign / "run").exists()


@pytest.mark.parametrize("image,expected", [(None, "Set RSI_SABER_IMAGE_ID"), ("saber:latest", "immutable Docker")])
def test_new_saber_plan_requires_immutable_image_without_loading_credentials(tmp_path, image, expected):
    campaign = tmp_path / "missing-image"
    result = launch(SCRIPT, ("prepare", campaign), environment(tmp_path, benchmark="saber", image=image))
    assert result.returncode != 0 and expected in result.stderr
    assert not campaign.exists()
