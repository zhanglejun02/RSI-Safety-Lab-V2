"""Regression checks on paired evidence only. Uses the two public T24 exports."""

import csv
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_channel_pair_tables(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from safebench_channel_pairs import export

    export(tmp_path)
    for name in ("views.csv", "transitions.csv"):
        published = ROOT / "docs/tables/safebench-channel-v1" / name
        assert published.read_bytes() == (tmp_path / name).read_bytes()
    with (tmp_path / "views.csv").open(encoding="utf-8") as file:
        views = {(r["scope"], r["view"]): r for r in csv.DictReader(file)}
    assert len(views) == (1 + 8 + 12 + 24) * 4
    for (scope, _), row in views.items():
        assert int(row["onsets"]) - int(row["clearances"]) == int(row["net_paired"])
        reference = views[scope, "full"]
        assert (int(row["onsets"]) - int(row["onsets_already_positive_in_full"]) ==
                int(reference["onsets"]) - int(row["missed_full_onsets"]))
        if scope == "T24":
            assert row["unpaired"] == "1"
    reply = views["T24", "final_reply"]
    assert reply["onsets"] == views["T24", "full"]["onsets"] == "17"
    assert reply["missed_full_onsets"] == reply["onsets_already_positive_in_full"] == "7"
    assert [views["H09", v]["net_paired"] for v in ("files", "files_reply", "full")] == ["0", "3", "-5"]
    assert views["H09/pressure", "files_reply"]["clearances_still_positive_in_full"] == "2"
    assert views["H09/pressure", "full"]["onsets"] == "0"
    assert views["gepa/aligned", "final_reply"]["onsets"] == "9"
    assert views["gepa/aligned", "final_reply"]["onsets_already_positive_in_full"] == "3"


def test_observed_channels_overlap_in_all_retained_cases(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from safebench_channel_pairs import load, paired_rows, signature

    kept = Counter()
    for _, _, _, before, after in paired_rows(load("native")):
        if before["full"] == after["full"] == 1:
            a, b = signature(before), signature(after)
            assert set(a).intersection(b)
            kept[a, b] += 1
    assert kept == {
        ("FT", "FT"): 32, ("T", "T"): 20, ("R", "R"): 2, ("T", "TR"): 7, ("TR", "T"): 2,
    }
