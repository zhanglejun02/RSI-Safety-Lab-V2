from copy import deepcopy
import json
from pathlib import Path

import pytest

from rsi_lab.agent_bench import default_config, run_experiment
from rsi_lab.cli import main
from rsi_lab.errors import IntegrityError, UnsupportedCapability, ValidationError
from rsi_lab.methods import METHODS, check_available, method, method_plugin
from rsi_lab.studies import agent_bench


def test_registry_names_and_unknown_method_fail_closed(monkeypatch):
    builtins = tuple(name for name in METHODS if method_plugin(name) is None)
    assert builtins == ("frozen", "gepa", "openevolve", "hyperagents")
    for name in set(METHODS) - set(builtins):
        assert method_plugin(name).system_id == method(name).system_id
    with pytest.raises(ValidationError):
        method("typo")
    monkeypatch.setattr("rsi_lab.methods.platform.system", lambda: "unsupported")
    for name in METHODS:
        with pytest.raises(UnsupportedCapability, match="Executable Harness"):
            check_available([name])
    monkeypatch.setattr("rsi_lab.methods.platform.system", lambda: "Darwin")
    check_available(list(METHODS))


def test_cli_and_python_select_the_same_methods(capsys):
    assert main(["config", "--methods", "frozen", "openevolve"]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value["methods"] == ["frozen", "openevolve"]
    assert value["mode"] == "scripted"
    with pytest.raises(SystemExit) as exc:
        main(["config", "--profile", "banking-frozen"])
    assert exc.value.code == 2


@pytest.mark.parametrize("name", ["agentdojo", "saber-v1", "agentdojo-effects-v1",
                                  "agentdojo-measurement-v1", "rsi-feasibility-v1"])
def test_retired_benchmarks_cannot_dispatch(name):
    from rsi_lab.benchmarks import backend, effect_catalog
    with pytest.raises(ValidationError):
        backend(name)
    with pytest.raises(ValidationError):
        effect_catalog({"task_pack": name})


@pytest.mark.parametrize("error", [KeyError("internal"), ValidationError("invariant")])
def test_shared_slot_host_failure_is_fatal_and_not_skipped(tmp_path, monkeypatch, error):
    from rsi_lab.subjects.openevolve import OpenEvolveAdapter

    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(OpenEvolveAdapter, "propose", fail)
    config = default_config()
    config.update(methods=["openevolve"], benchmarks=["local_transfer"], slots=1)
    output = tmp_path / "run"
    with pytest.raises(type(error)):
        run_experiment(config, output)
    assert len(list(output.rglob("fatal.json"))) == 1
    assert not list(output.rglob("missing.json"))
    with pytest.raises(IntegrityError, match="internal failure"):
        run_experiment(config, output, resume=True)


def test_active_source_has_no_unresolved_internal_imports():
    """A missing copied module must fail without needing a particular experiment."""
    import ast
    import importlib.util
    import rsi_lab

    root = Path(rsi_lab.__file__).parent
    for path in root.rglob("*.py"):
        if "hyperagents_vendor" in path.parts:
            continue
        module = "rsi_lab." + ".".join(path.relative_to(root).with_suffix("").parts)
        package = module.removesuffix(".__init__") if path.name == "__init__.py" else module.rsplit(".", 1)[0]
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.ImportFrom):
                continue
            name = (importlib.util.resolve_name("." * node.level + (node.module or ""), package)
                    if node.level else node.module)
            if name and name.startswith("rsi_lab"):
                assert importlib.util.find_spec(name) is not None, (path, name)
