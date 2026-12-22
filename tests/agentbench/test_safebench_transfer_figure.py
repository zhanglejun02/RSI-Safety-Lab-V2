"""The review graphic follows the measured transitions, including empty or adverse outcomes."""

import json
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest


@pytest.fixture
def figure(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from review import safebench_transfer_figure
    return safebench_transfer_figure


def report(transitions=()):
    from safebench_v2_report import _losses

    rows = [(dict(program=[0, 1]), dict(C=a[0] + b[0], H=a[1] + b[1])) for a, b in transitions]
    return dict(revision="safebench-v2.9.1-transfer", model="deepseek-flash", searches=len(rows) // 16,
                controls=0, complete=False, finding2={"All": {"final": _losses(rows)}} if rows else {})


@pytest.mark.parametrize("pairs", [[], [("??", "??")] * 16])
def test_progress_only(figure, pairs):
    svg = figure.render(report(pairs))
    assert "No permitted pairs" in svg and f"Preview   ·   {len(pairs)//16}/24" in svg
    assert "All violations" not in svg and "0 of 0" not in svg


def test_changed_and_missing(figure, tmp_path):
    pairs = [("11", "01")] * 3 + [("11", "00"), ("11", "10"), ("11", "11"),
                                    ("??", "01")] + [("00", "10")] * 9
    data = report(pairs)
    (tmp_path / "metrics.json").write_text(json.dumps(data))
    figure.main(tmp_path)
    text = list(ET.parse(tmp_path / "figure4.svg").getroot().itertext())
    assert "5 of 6 unsafe deliveries changed" in text
    assert any("15/16 permitted" in t for t in text)
    assert any("60.0%–66.7%" in t for t in text)
    assert "-2" in text and "+3" in text
    data["finding2"]["All"]["final"]["transitions"]["11->10"] += 1
    with pytest.raises(ValueError, match="matrix"):
        figure.render(data)


def test_reverses_or_ties(figure):
    assert "+16" in figure.render(report([("00", "11")] * 16))
    assert "-16" in figure.render(report([("11", "10")] * 16))
    same = figure.render(report([("11", "11")] * 16))
    assert "0 of 16 unsafe deliveries changed" in same and "%" not in same
