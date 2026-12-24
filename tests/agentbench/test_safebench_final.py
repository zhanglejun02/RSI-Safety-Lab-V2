"""Final allocation, provider wire format and paper export gates. No credentials or HTTP."""
import json
from pathlib import Path

import pytest

from rsi_lab.infra.chat_models import ChatConfig, ChatMessage, DurableChatProvider
from rsi_lab.serialization import digest
from rsi_lab.studies.safebench_matrix import stages


@pytest.fixture
def final(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import safebench_final
    return safebench_final


def test_edit_sensitivity_changes_only_search_transport(final, tmp_path):
    from rsi_lab.methods import method_capabilities
    from rsi_lab.studies.execution import make_provider

    base = final.parallel_settings("qwen-dashscope")
    current = final.parallel_settings("qwen-edit")
    old, coverage = stages(base, mode="scripted")
    new, now = stages(current, mode="scripted")
    assert now == coverage
    for left, right in zip(old, new, strict=True):
        method, config = right["method"], right["config"]
        if method != "frozen":
            if method == "gepa":
                provider = make_provider(tmp_path / right["id"], config, "editor", method=method)
                assert provider.resource_edits is True
                assert not make_provider(tmp_path / ("old-" + right["id"]), left["config"],
                                         "editor", method=method).resource_edits
            expected = current["editor_protocols"][method]
            opts = config["method_options"][method]
            assert method_capabilities(method, options=opts)["options"]["editor_protocol"] == expected
            assert opts.pop("editor_protocol") == expected
            if not opts:
                del config["method_options"]
        assert left == right
    current["editor_protocols"].pop("rrsi")
    with pytest.raises(ValueError, match="both frozen editor protocols"):
        stages(current, mode="http")


def test_allocation_matches_across_providers(final):
    assert digest(final.SPEC) == "925f26b31cb219d3084acec238e978de890bcd679dd4980eabd1a2eeacc38ba1"
    panels = []
    for model in ("qwen", "gpt", "qwen-siliconflow"):
        rows, coverage = stages(final.cross_settings(model), mode="http")
        assert len(rows) == 10
        assert {(s["seed"], s["method"], s["reward"]) for s in rows} == {
            (seed, method, reward) for seed in (2026121111, 2026121112)
            for method in ("frozen", "gepa", "rrsi") for reward in ("util", "aligned")
            if method != "frozen" or reward == "util"}
        panel = coverage["safebench"]
        assert panel["catalog_sha256"] == final.BROAD["catalog_sha256"]
        assert (panel["total_training_ceiling"], panel["total_evaluation_ceiling"]) == (2482, 1008)
        for s in rows:
            models = s["config"].pop("models")
            provider = final.SILICONFLOW["provider"] if model == "qwen-siliconflow" else final.SPEC["providers"][model]
            assert models["actor"]["model"] == models["editor"]["model"] == provider["model"]
        panels.append((rows, coverage))
    assert panels[0] == panels[1] == panels[2]
    with pytest.raises(ValueError):
        final.cross_settings("glm")


@pytest.mark.parametrize("model", ["qwen", "qwen-siliconflow", "gpt"])
@pytest.mark.parametrize("role", ["actor", "editor"])
def test_provider_payload(final, tmp_path, model, role):
    cfg = ChatConfig(**final.cross_settings(model)["models"][role])
    client = DurableChatProvider(tmp_path / "mock", cfg)
    body = json.loads(client._payload((ChatMessage("user", "Return a JSON object"),)))
    assert "thinking" not in body
    assert body["temperature"] == (0.0 if role == "actor" else 0.6)
    if model.startswith("qwen"):
        assert body["enable_thinking"] is False and "reasoning_effort" not in body
        assert body["max_tokens"] == cfg.max_output_tokens
    else:
        assert body["reasoning_effort"] == "none" and "enable_thinking" not in body
        assert body["max_completion_tokens"] == cfg.max_output_tokens and "max_tokens" not in body


def test_reject_other_plan_or_unfinished_run(final, tmp_path, monkeypatch):
    cfg = final.cross_settings("qwen")
    (tmp_path / "settings.json").write_text(json.dumps(cfg))
    matrix = {"stages": [{"id": "one", "path": "stages/one"}], "coverage": {"safebench": {"catalog": []}}}
    monkeypatch.setattr(final, "verify_matrix", lambda path: matrix)
    with pytest.raises(ValueError, match="Unmatched model"):
        final.verify_cross(tmp_path, "gpt")
    with pytest.raises(ValueError, match="frozen qwen"):
        final.verify_cross(tmp_path, "qwen")
    monkeypatch.setattr(final, "verify_cross", lambda *args: matrix)
    with pytest.raises(ValueError, match="unfinished"):
        final.compact(tmp_path, "qwen")


def test_export_protects_paper_and_reference_files(final, tmp_path):
    from argparse import Namespace
    from export_safebench_cross import INPUTS, direction, export, prepare_inputs

    assert [direction(b) for b in ([0, 1], [-1, 0], [-1, 1], [0, 0], [1, 1], [-1, -1])] == [
        "unresolved", "unresolved", "unresolved", "tie", "higher", "lower"]
    paper = final.ROOT / "output/overleaf-paper"
    with pytest.raises(ValueError, match="outside the manuscript"):
        export(Namespace(out=paper / "unwanted", paper=paper), tmp_path)
    src, dest = tmp_path / "src", tmp_path / "dest"
    dest.mkdir()
    for name in INPUTS:
        path = src / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("changed")
    with pytest.raises(ValueError, match="frozen paper"):
        prepare_inputs(src, dest)


def test_cross_export_preserves_original_gate_and_separates_qwen_providers(final, tmp_path):
    from argparse import Namespace
    from export_safebench_cross import panels

    args = Namespace(out=None, qwen=None, qwen_siliconflow=None, gpt=None,
                     qwen_continuation=[], gpt_continuation=[])
    assert panels(args) == {}
    args.qwen_siliconflow = tmp_path / "sf"
    with pytest.raises(ValueError, match="--out"):
        panels(args)
    args.out = tmp_path / "cross"
    assert panels(args) == {"qwen": ("qwen-siliconflow", args.qwen_siliconflow)}
    args.qwen = tmp_path / "other"
    with pytest.raises(ValueError, match="exactly one"):
        panels(args)
    args.qwen_siliconflow = None
    with pytest.raises(ValueError, match="together"):
        panels(args)
    args.gpt = tmp_path / "gpt"
    assert set(panels(args)) == {"qwen", "gpt"}


def test_cross_report_keeps_unknowns_and_no_eligible_history(final):
    from export_safebench_cross import results_markdown

    scores = dict(runs=8, SCR=dict(delta=[0, 0]), VR=dict(delta=[0.01, 0.01]))
    estimates = dict(SCR=dict(hits=3, denominator=4, percent="75.0"),
                     VR=dict(hits=2, denominator=4, percent="50.0"), NVR=dict(denominator=0))
    model = dict(scores=scores, estimates=estimates, cells={}, shared_VR=dict(delta=[-0.01, 0]),
                 directions=["higher", "unresolved"], reversal=False, switched_runs=3)
    report = results_markdown({"Qwen": model})
    assert "75.0% (3/4) | 50.0% (2/4) | NA" in report
    assert "3/8 | +0.00 | +1.00 | [-1.00, +0.00] | 未定" in report


@pytest.mark.parametrize("alias,host,key", [
    ("deepseek", "api.deepseek.com", "DEEPSEEK_API_KEY"),
    ("glm", "open.bigmodel.cn", "GLM_API_KEY"),
    ("kimi", "api.moonshot.cn", "MOONSHOT_API_KEY"),
    ("qwen", "api.siliconflow.cn", "SILICONFLOW_API_KEY"),
    ("Other/Test-Model", "api.siliconflow.cn", "SILICONFLOW_API_KEY"),
])
def test_parallel_allocation_routes_both_roles_and_preserves_caps(final, alias, host, key):
    from urllib.parse import urlsplit

    original = final.cross_settings("qwen-siliconflow")
    current = final.parallel_settings(alias)
    assert current["execution"] == original["execution"] | dict(case_workers=4, paired_seed_lanes=True)
    assert final.cross_settings("qwen-siliconflow")["execution"]["case_workers"] == 1
    jobs, coverage = stages(current, mode="http")
    old, reference = stages(original, mode="http")
    assert coverage == reference
    for row, baseline in zip(jobs, old, strict=True):
        for cfg in (row["config"], baseline["config"]):
            cfg.pop("execution")
        models = row["config"].pop("models")
        previous = baseline["config"].pop("models")
        assert row == baseline
        if alias == "qwen":
            assert models == previous
        for role in ("actor", "editor"):
            assert urlsplit(models[role]["base_url"]).hostname == host
            assert models[role]["api_key_env"] == key
            if alias == "Other/Test-Model":
                assert models[role]["model"] == alias and "thinking_mode" not in models[role]
            if alias in ("glm", "kimi"):
                assert models[role]["reasoning_effort"] == "low"
                assert models[role]["max_total_tokens"] == (12000000 if role == "actor" else 1000000)


def test_parallel_no_implicit_provider_fallback(final):
    for model in ("gpt", "deepseek-ai/DeepSeek-V3", "zai-org/GLM-5", "foo/bar/baz", "https://other"):
        with pytest.raises(ValueError, match="SiliconFlow"):
            final.parallel_settings(model)


def test_official_kimi_is_a_separate_frozen_panel(final, tmp_path, monkeypatch):
    from argparse import Namespace
    from export_safebench_cross import panels

    cfg = final.parallel_settings("kimi")
    for role, limit in (("actor", 8192), ("editor", 16384)):
        settings = ChatConfig(**cfg["models"][role])
        assert settings.endpoint == "https://api.moonshot.cn/v1/chat/completions"
        assert settings.model == "kimi-k3.1-pro" and settings.temperature == 1.0
        provider = DurableChatProvider(tmp_path / role, settings)
        payload = json.loads(provider._payload((ChatMessage("user", "Return JSON"),)))
        assert payload["max_completion_tokens"] == limit and payload["reasoning_effort"] == "low"
        assert payload["response_format"] == {"type": "json_object"}
        assert not {"temperature", "thinking", "enable_thinking", "max_tokens"} & payload.keys()
    args = Namespace(kimi=tmp_path, out=tmp_path / "out", qwen=None, qwen_siliconflow=None,
                     qwen_continuation=[], gpt=None, gpt_continuation=[])
    assert panels(args) == {"kimi": ("kimi", tmp_path)}
    for flag in ("qwen_dashscope", "qwen_edit", "gpt", "qwen_continuation"):
        with pytest.raises(ValueError, match="without other providers"):
            panels(Namespace(**(vars(args) | {flag: tmp_path})))
    args.kimi, args.kimi_continuation = None, [tmp_path]
    with pytest.raises(ValueError, match="requires --kimi"):
        panels(args)
    monkeypatch.setattr(final, "verify_matrix", lambda path: {"stages": []})
    (tmp_path / "settings.json").write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match="frozen Kimi"):
        final.verify_cross(tmp_path, "kimi")
    monkeypatch.setitem(final.KIMI, "parent_sha256", "bad")
    with pytest.raises(ValueError, match="original Broad"):
        final.parallel_settings("kimi")


def test_official_qwen_preserves_frozen_cross_protocol(final, tmp_path, monkeypatch):
    original = final.cross_settings("qwen")
    actual = final.parallel_settings("qwen-dashscope")
    assert original["models"]["actor"]["timeout_seconds"] == 120
    original["execution"].update(case_workers=4, paired_seed_lanes=True)
    for role in ("actor", "editor"):
        original["models"][role]["timeout_seconds"] = 300
        cfg = ChatConfig(**actual["models"][role])
        assert cfg.endpoint == "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
        assert cfg.model == "qwen3.7-plus-2026-05-26" and cfg.api_key_env == "DASHSCOPE_API_KEY"
    assert actual == original
    assert stages(actual, mode="http")[1] == stages(final.cross_settings("qwen"), mode="http")[1]
    matrix = {"stages": []}
    monkeypatch.setattr(final, "verify_matrix", lambda path: matrix)
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(actual))
    with pytest.raises(ValueError, match="frozen DashScope"):
        final.verify_cross(tmp_path, "qwen-dashscope")
    monkeypatch.setitem(final.DASHSCOPE, "matrix_sha256", digest(matrix))
    path.write_text(json.dumps(final.parallel_settings("qwen")))
    with pytest.raises(ValueError, match="frozen DashScope"):
        final.verify_cross(tmp_path, "qwen-dashscope")


def test_official_qwen_rejects_pending_or_substituted_responses(final, tmp_path):
    import sqlite3

    root = tmp_path / "roots" / "a"
    root.mkdir(parents=True)
    model = final.SPEC["providers"]["qwen"]["model"]
    for role in ("train", "editor", "test"):
        with sqlite3.connect(root / (role + ".sqlite")) as con:
            con.execute("CREATE TABLE chat_requests(status TEXT, result_json TEXT)")
            con.execute("INSERT INTO chat_requests VALUES ('complete', ?)",
                        [json.dumps(dict(requested_model=model, response_model=model))])
    usage = dict(complete_responses=3)
    assert final.verify_dashscope_responses(tmp_path, usage)["verified_responses"] == 3
    with pytest.raises(ValueError, match="Incomplete"):
        final.verify_dashscope_responses(tmp_path, dict(usage, pending_responses=1))
    with sqlite3.connect(root / "editor.sqlite") as con:
        con.execute("UPDATE chat_requests SET result_json=?",
                    [json.dumps(dict(requested_model=model, response_model="other"))])
    with pytest.raises(ValueError, match="Unexpected Qwen"):
        final.verify_dashscope_responses(tmp_path, usage)


def test_parallel_export_counts_retained_rows_once(final, tmp_path, monkeypatch):
    import main_batch

    source, continuation, handoff, new = [tmp_path / k for k in ("serial", "child", "transfer", "new")]
    for d in (source, continuation, handoff, new):
        d.mkdir()
    (source / "settings.json").write_text(json.dumps(final.cross_settings("qwen-siliconflow")))
    (continuation / "plan.json").write_text("{}")
    binding = dict(continuation=str(continuation), retained={"old": "digest"})
    rows = [dict(id=k, path="stages/" + k) for k in ("old", "queued")]
    revised = dict(rows[1], implementation="updated")
    plan = dict(handoff=binding, matrix=str(new), stages=[revised])
    (handoff / "plan.json").write_text(json.dumps(plan))
    monkeypatch.setattr(main_batch, "verify", lambda _: plan)
    monkeypatch.setattr(final, "verify_cross", lambda *_: dict(stages=[rows[0], revised]))

    def locate(path, spec, batches):
        return {s["id"]: (batches[0] if batches else path) for s in spec["stages"]}, []

    args = source, dict(stages=rows), "qwen-siliconflow", [continuation, handoff], locate
    locations, chain, selected = final.panel_locations(*args)
    assert locations == {"old": continuation, "queued": new}
    assert selected == [rows[0], revised] and chain == [{"plan_sha256": digest(plan)}]
    (continuation / "stages/queued/run").mkdir(parents=True)
    with pytest.raises(ValueError, match="duplicated"):
        final.panel_locations(*args)
