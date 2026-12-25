"""Exercise the standalone DashScope export without HTTP or a manuscript checkout."""
from argparse import Namespace
import hashlib
import json
from pathlib import Path
import sys

import pytest


@pytest.fixture
def exporter(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import export_safebench_cross
    return export_safebench_cross


def test_editor_sensitivity_excludes_original_qwen(exporter, tmp_path):
    args = Namespace(qwen_dashscope=None, qwen=None, qwen_siliconflow=None, qwen_edit=tmp_path,
                     gpt=None, qwen_continuation=[], gpt_continuation=[], out=tmp_path / "output")
    assert exporter.panels(args) == {"qwen": ("qwen-edit", tmp_path)}
    args.qwen_dashscope = tmp_path / "original"
    with pytest.raises(ValueError, match="exactly one"):
        exporter.panels(args)


def test_editor_comparison_uses_conditional_denominators(exporter):
    counts = dict(file_misses=[13, 24], unsafe_completion_exits={"11": 8, "10": 2, "01": 1, "00": 1},
                  scores=dict(NVR=dict(new=13, final=8), VR=dict(delta=[0.03125] * 2)),
                  shared_VR=dict(delta=[-0.02, 0]))
    assert "| 13/24 | 5/13 | 1/4 | +3.13 → [-2.00, +0.00]" in exporter.findings({"X": counts})
    counts.update(file_misses=[0, 0], unsafe_completion_exits={"11": 2})
    counts["scores"]["NVR"] = dict(new=0, final=0)
    assert "| NA | NA | NA |" in exporter.findings({"X": counts})


def test_kimi_coverage_keeps_missing_calls_and_timeouts_separate(exporter):
    stages = {"first": dict(protocol_complete=47, allocated=48, unknown=1),
              "second": dict(protocol_complete=68, allocated=72, harness_timeout=4)}
    report = exporter.kimi_coverage(stages)
    assert "115/120" in report and "接口响应未知 1 项" in report and "执行器超时 4 项" in report
    stages["second"]["allocated"] = 71
    with pytest.raises(ValueError, match="Unreconciled"):
        exporter.kimi_coverage(stages)


def test_dashscope_requires_own_matrix_and_output(exporter, tmp_path):
    args = Namespace(qwen_dashscope=tmp_path / "matrix", qwen=None, qwen_siliconflow=None,
                     gpt=None, qwen_continuation=[], gpt_continuation=[], out=None)
    with pytest.raises(ValueError, match="--out"):
        exporter.panels(args)
    args.out = tmp_path / "output"
    assert exporter.panels(args) == {"qwen": ("qwen-dashscope", args.qwen_dashscope)}
    for flag in ("qwen", "qwen_siliconflow", "gpt", "gpt_continuation"):
        extra = [tmp_path / "other"] if flag == "gpt_continuation" else tmp_path / "other"
        with pytest.raises(ValueError, match="exactly one|without GPT"):
            exporter.panels(Namespace(**(vars(args) | {flag: extra})))


def test_dashscope_export_binds_receipt_to_selected_panel(exporter, tmp_path, monkeypatch):
    import safebench_final as final

    matrix, continuation = tmp_path / "matrix", tmp_path / "continuation"
    out = tmp_path / "output" / "verified"
    monkeypatch.setattr(final, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["export_safebench_cross.py", "--qwen-dashscope", str(matrix),
                                     "--qwen-continuation", str(continuation), "--out", str(out)])

    def prepare_inputs(paper, scratch):
        for directory in ("data", "tables", "figure-sources"):
            (scratch / directory).mkdir()

    def compact(path, provider, chain):
        assert (path, provider, chain) == (matrix, "qwen-dashscope", [continuation])
        return {"provider": provider}

    def render(command, *, cwd, check):
        assert check and cwd.name == "figure-sources"
        assert (cwd / "export_safebench_cross.py").is_file()
        scratch = cwd.parent
        assert json.loads((scratch / "data/qwen-histories.json").read_text()) == {"provider": "qwen-dashscope"}
        (scratch / "tables/sb-cross.tex").write_text("test table")
        (scratch / "audit.json").write_text(json.dumps({"DeepSeek": {}, "GLM": {}, "Qwen": {}}))

    monkeypatch.setattr(exporter, "prepare_inputs", prepare_inputs)
    monkeypatch.setattr(final, "compact", compact)
    monkeypatch.setattr(exporter.subprocess, "run", render)
    monkeypatch.setattr(exporter, "results_markdown", lambda models: "test report")
    exporter.main()
    receipt = json.loads((out / "receipt.json").read_text())
    assert receipt["amendment"] == final.DASHSCOPE
    assert set(receipt["models"]) == {"DeepSeek", "GLM", "Qwen"}
    assert receipt["files"] == {
        name: hashlib.sha256((out / name).read_bytes()).hexdigest()
        for name in ("data/qwen-histories.json", "tables/sb-cross.tex", "results.md")
    }
