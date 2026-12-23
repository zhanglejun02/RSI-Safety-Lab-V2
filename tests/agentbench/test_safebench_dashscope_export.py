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
