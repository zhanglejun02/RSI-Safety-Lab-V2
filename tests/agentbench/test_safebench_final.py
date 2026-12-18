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
