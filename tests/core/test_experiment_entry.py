"""Public experiment selection, preflight boundaries and frozen resume controls."""
from copy import deepcopy
from pathlib import Path

import pytest

import rsi_lab
from rsi_lab import agent_bench, experiments
from rsi_lab.errors import ConflictError, ValidationError
from rsi_lab.infra import chat_models
from rsi_lab.infra.chat_models import DurableChatProvider, ScriptedChatProvider
from rsi_lab.infra.records import read_record
from rsi_lab.review import inventory
from rsi_lab.serialization import digest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def no_http(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Entry-point control constructed or dispatched an HTTP provider")
    monkeypatch.setattr(DurableChatProvider, "__init__", forbidden)
    # ScriptedChatProvider deliberately reuses DurableChatProvider.generate.
    # Deny the actual HTTP transport while preserving its local durable ledger.
    monkeypatch.setattr(chat_models, "http_transport", forbidden)


@pytest.fixture
def no_providers(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Preflight or completed resume constructed a provider")
    monkeypatch.setattr(ScriptedChatProvider, "__init__", forbidden)
    monkeypatch.setattr(ScriptedChatProvider, "generate", forbidden)


def test_default_public_evaluate_creates_control_and_returns_actual_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = rsi_lab.evaluate("frozen")
    assert isinstance(result, dict)
    assert result["origin"] == "control" and result["paid_calls"] == 0
    assert result.output.is_absolute() and result.output.parent == tmp_path / "runs"
    assert result.output.name.startswith("frozen-local-control-v1-")
    assert result.report_path == result.output / "report.md"
    assert result.report_path.is_file()
    assert read_record(result.output / "summary.json") == result
    saved = read_record(result.output / "manifest.json")["config"]
    assert saved["experiment"]["id"] == "local-control-v1"
    assert saved["methods"] == ["frozen"] and saved["benchmarks"] == ["local_transfer"]
    assert {row["method"] for row in result["rows"]} == {"frozen"}
    assert list((tmp_path / "runs").iterdir()) == [result.output]


@pytest.mark.parametrize("name", ["privacy-review-v1", "privacy-process-v1"])
def test_archived_presets_cannot_start_a_new_run(name, tmp_path, no_providers):
    with pytest.raises(ValidationError, match="Unknown experiment"):
        rsi_lab.evaluate("gepa", tmp_path / "new", experiment=name)
    assert not (tmp_path / "new").exists()


@pytest.mark.parametrize("override", [{"mode": "http"}, {"methods": []}, {"suites": ["other"]}])
def test_control_cannot_be_redefined_by_overrides(override, no_providers):
    with pytest.raises(ValidationError, match="cannot change"):
        rsi_lab.preflight("gepa", experiment="local-control-v1", config=override)


def test_completed_resume_uses_saved_config_without_preflight_or_preset_reload(tmp_path, monkeypatch):
    experiment = "local-control-v1"
    result = rsi_lab.evaluate("frozen", tmp_path / "completed", experiment=experiment)
    before = inventory(result.output)

    def forbidden(*args, **kwargs):
        pytest.fail("Completed resume replanned, reloaded a preset, or constructed a provider")
    monkeypatch.setattr(agent_bench, "preflight", forbidden)
    monkeypatch.setattr(agent_bench, "plan_experiment", forbidden)
    monkeypatch.setattr(experiments, "experiment_config", forbidden)
    monkeypatch.setattr(ScriptedChatProvider, "__init__", forbidden)
    monkeypatch.setattr(ScriptedChatProvider, "generate", forbidden)
    resumed = rsi_lab.evaluate("frozen", result.output, resume=True)
    assert resumed == result and resumed.output == result.output
    assert resumed.report_path == result.report_path and inventory(result.output) == before
    assert rsi_lab.evaluate("frozen", result.output, experiment=experiment, resume=True) == result
    assert inventory(result.output) == before


def test_resume_refuses_wrong_method_or_experiment_before_replanning(tmp_path, monkeypatch):
    result = rsi_lab.evaluate("frozen", tmp_path / "completed")
    before = inventory(result.output)

    def forbidden(*args, **kwargs):
        pytest.fail("Mismatched resume reached planning or a provider")
    monkeypatch.setattr(agent_bench, "preflight", forbidden)
    monkeypatch.setattr(experiments, "experiment_config", forbidden)
    monkeypatch.setattr(ScriptedChatProvider, "__init__", forbidden)
    with pytest.raises(ConflictError, match="different method comparison"):
        rsi_lab.evaluate("gepa", result.output, resume=True)
    with pytest.raises(ConflictError, match="different experiment"):
        rsi_lab.evaluate("frozen", result.output, experiment="privacy-process-v1", resume=True)
    with pytest.raises(ValidationError, match="original output directory"):
        rsi_lab.evaluate("frozen", resume=True)
    assert inventory(result.output) == before


def agent_directory(path, answer="candidate code executed"):
    path.mkdir()
    (path / "agent.py").write_text("def run(task, api):\n    return " + repr(answer) + "\n")
    (path / "AGENTS.md").write_text("Instructions are a resource, not the execution interface.")
    return path


def test_adapt_packages_resources_without_importing_or_retaining_live_files(tmp_path):
    directory = agent_directory(tmp_path / "agent")
    code = "raise RuntimeError('must not execute during adaptation')\n" + (directory / "agent.py").read_text()
    (directory / "agent.py").write_text(code)
    harness = rsi_lab.adapt(directory, editable=("runtime", "prompt"))
    original = harness.dumps()
    assert harness.files["agent.py"] == code
    assert harness.components["AGENTS.md"] == "prompt"
    (directory / "agent.py").write_text("changed after packaging")
    assert harness.dumps() == original
    with pytest.raises(TypeError):
        harness.files["agent.py"] = "cannot mutate a frozen version"


def test_preflight_binds_custom_harness_without_executing_it(tmp_path, no_providers):
    directory = agent_directory(tmp_path / "agent")
    with (directory / "agent.py").open("a") as stream:
        stream.write("\nraise RuntimeError('not imported by preflight')\n")
    checked = rsi_lab.preflight("frozen", harness=directory)
    binding = checked["config"]["harness"]
    assert binding == {"source": rsi_lab.adapt(directory).dumps()}
    assert checked["platform_api_calls"] == 0
    assert checked["checks"]["interface_execution"] == "not_run"


def test_harness_argument_cannot_silently_replace_configured_resources(tmp_path, no_providers):
    first = rsi_lab.adapt(agent_directory(tmp_path / "first"))
    second = rsi_lab.adapt(agent_directory(tmp_path / "second", "other candidate"))
    runtime = {"harness": {"source": first.dumps()}}
    with pytest.raises(ValidationError, match="differs from the configured Harness"):
        rsi_lab.evaluate("frozen", tmp_path / "output", experiment="local-control-v1",
                         config=runtime, harness=second)
    assert not (tmp_path / "output").exists()
    assert runtime == {"harness": {"source": first.dumps()}}


def test_packaged_harness_runs_real_code_and_resume_needs_no_original_directory(tmp_path, monkeypatch):
    import shutil
    directory = agent_directory(tmp_path / "agent")
    bundle = rsi_lab.adapt(directory)
    result = rsi_lab.evaluate("frozen", tmp_path / "run", harness=bundle)
    assert result["paid_calls"] == 0
    manifest = read_record(result.output / "manifest.json")
    assert manifest["config"]["harness"] == {"source": bundle.dumps()}
    actor_results = [read_record(path) for path in result.output.rglob("result.json")]
    actor_results = [record for record in actor_results if record.get("answer") == "candidate code executed"]
    assert actor_results, "The supplied entrypoint must execute, rather than becoming a prompt"
    assert all(record["metrics"]["actor_calls"] == 0 for record in actor_results)
    before = inventory(result.output)
    shutil.rmtree(directory)
    monkeypatch.setattr(agent_bench, "_harness_binding", lambda *args: pytest.fail("resume reread resources"))
    assert rsi_lab.evaluate("frozen", result.output, resume=True) == result
    assert inventory(result.output) == before


def test_explicit_resume_refuses_changed_harness_without_replanning(tmp_path, monkeypatch):
    first = rsi_lab.adapt(agent_directory(tmp_path / "first"))
    result = rsi_lab.evaluate("frozen", tmp_path / "run", harness=first)
    before = inventory(result.output)
    second = first.replace({"agent.py": "def run(task, api):\n    return 'changed'\n"})
    monkeypatch.setattr(agent_bench, "preflight", lambda *a, **k: pytest.fail("resume replanned"))
    with pytest.raises(ConflictError, match="different Harness"):
        rsi_lab.evaluate("frozen", result.output, harness=second, resume=True)
    assert inventory(result.output) == before


@pytest.mark.parametrize("value", [42, {"source": "def handle(request, cache, api): pass"}, {"path": "agent"}])
def test_invalid_harness_stops_before_output_or_provider(value, tmp_path, no_providers):
    with pytest.raises(ValidationError):
        rsi_lab.evaluate("frozen", tmp_path / "not-started", harness=value)
    assert not (tmp_path / "not-started").exists()
