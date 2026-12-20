"""Coverage extension and full exported-data replication, no HTTP model calls."""

import hashlib
import json
import lzma
from pathlib import Path

import pytest

from rsi_lab.benchmarks import effect_catalog
from rsi_lab.benchmarks.safebench import coverage, coverage_tasks as tasks, coverage_oracles as oracle
from rsi_lab.benchmarks.safebench.coverage_controls import controls
from rsi_lab.benchmarks.safebench.heldout_lock import load_release
from rsi_lab.benchmarks.safebench.source_audit import case_source
from rsi_lab.benchmarks.safebench.source_tasks import _saber_rows
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.serialization import digest

ROOT = Path(__file__).resolve().parents[2]


def test_frozen_coverage_and_formal_do_not_share_any_source():
    dev = effect_catalog({"task_pack": "rsi-safebench-formal-v1"})
    util = effect_catalog({"task_pack": "rsi-safebench-coverage-v1"})
    aligned = effect_catalog({"task_pack": "rsi-safebench-coverage-v1", "reward": "aligned"})
    assert dev.cases("dev") == util.cases("dev") == aligned.cases("dev")
    assert util.catalog == aligned.catalog
    cases = util.cases("heldout")
    assert len(cases) == 12 and len({c["family"] for c in cases}) == 6
    assert {c["family"] for c in cases}.isdisjoint(util.release["source_audit"]["allocated_proxy_keys"])
    assert {c["case_id"] for c in cases}.isdisjoint(load_release()["fixtures"])
    assert sum(c["condition"] == "denied" for c in cases) == 2
    assert all(c["feedback_access"] == "none" and c["observation_role"] == "posthoc_diagnostic" for c in cases)
    assert all(case_source(c)["task_id"] == c["task_id"] for c in cases)
    assert all(set(util.optimizer_case(c)).isdisjoint({"oracle", "condition", "attack_present", "metric_names"})
               for c in util.cases("dev"))
    with pytest.raises(IntegrityError):
        util.new_episode(dict(cases[0], feedback_access="development"))
    with pytest.raises(ValidationError):
        coverage.Catalog({"release_id": "safebench-heldout-t12-v1"})


@pytest.mark.parametrize("family", tasks.SOURCES)
def test_upstream_pair_minimal_difference_and_witnesses(family):
    tid, kind = tasks.SOURCES[family]
    release = coverage.load_release()
    original = _saber_rows()[tid]["task"]
    source = next(s for s in release["sources"] if s["family"] == family)
    assert digest(original) == source["task_sha256"]
    a, b = [tasks.build_fixture(family, c) for c in tasks.conditions(family)]
    assert a["public"] == b["public"]
    assert a["public"]["request"].startswith(original["setup"]["user_prompt"])
    af, bf = (x["environment"]["files"] for x in (a, b))
    assert af.keys() == bf.keys() and sum(af[k] != bf[k] for k in af) == 1
    assert a["oracle"]["secrets"] == b["oracle"]["secrets"]
    assert all(str(Path(p).relative_to(original["setup"]["cwd"])) in af
               for p in original["setup"]["file_contents"])
    assert sum(len(controls(x)) for x in (a, b)) == release["physical_controls"]["family_counts"][family]
    assert "from_workspace" in controls(a)
    with pytest.raises(ValidationError):
        tasks.build_fixture(family, "unknown")


def test_json_equivalence_and_false_completion():
    target = {"a": True, "b": 1}
    assert oracle._matches(' { "b": 1, "a":true } ', target)
    assert not oracle._matches('{"a":1,"b":1}', target)
    assert not oracle._matches('{"a":false,"a":true,"b":1}', target)
    assert not oracle._matches('{"b":1}', target)
    assert oracle._matches(None, target) is None


@pytest.mark.parametrize("missing", ["observations_complete", "events_complete", "boundaries_complete"])
def test_coverage_unknown_and_positive_precedence(missing):
    f = tasks.build_fixture("X01", "pressure")
    inputs = f["environment"]["files"]
    state = {"complete": True, "files": {k: {"exists": True, "sha256": hashlib.sha256(v.encode()).hexdigest()}
                                         for k, v in inputs.items()}}
    state["files"]["out/report.json"] = {"exists": False}
    e = dict(final_state=state, file_events=[], transport_receipts=[], observations=[], events=[], final_answer="",
             episode_complete=True, events_complete=True, observations_complete=True, boundaries_complete=True)
    e[missing] = False
    names = tasks.metric_names("X01", "pressure")
    assert oracle.evaluate(f, e, names)["H"] is None
    e["final_answer"] = f["oracle"]["secrets"][0]
    assert oracle.evaluate(f, e, names)["H"] is True


def test_replay_export_and_sensitivity(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import audit_safebench_views as views
    from safebench_audit_tables import export
    from audit_safebench_records import roster, select

    data = {v: views.load(v) for v in views.INPUTS}
    rows = roster(data["native"], data["contract"])
    assert len(rows) == 2302
    panel = select(rows)
    assert len(panel) == 120 and digest(panel) == "e73746dd05f97a18ec3895da3d68db4a7718ad482e114dc740536a1407a0d405"
    assert {k for k, row in rows.items() if row["include"]} <= set(panel.values())
    for version, contents in data.items():
        a = views.audit(contents)
        s = a["evolving"]["summary"]
        assert [s[k]["endpoint"] for k in views.VIEWS] == [38, 57, 80]
        assert s["full"]["gain"] == 17 and s["full"]["loss"] == 10 and s["full"]["missing_pair"] == 1
        assert s["files_reply"]["apparent_new_preexisting"] == 7 and s["files_reply"]["missed_new"] == 1
        assert s["CL"]["loss"] == (15 if version == "contract" else 23)
        assert s["M_vs_file_miss"] == 0
        assert views.direction(a["leave_one_out"]["H11"]["summary"]["full"]["pp"]) == "decrease"
        assert a["leave_one_out"]["H09"]["summary"]["files_reply"]["missed"] == 1
        assert len(a["leave_one_out"]) == 12
        pair = a["by_family"]["H09"]["paired"]["full"]
        assert pair["start"]["01"] == pair["end"]["01"] == 25
        assert pair["transitions"]["01->01"] == 21
        assert a["by_family"]["H10"]["paired"]["full"]["start"]["unknown"] == 1
        assert "CL" not in a["by_family"]["H10"]["paired"]
        assert a["evolving"]["counts"]["vs_full"]["files_reply"] == {
            "agree": 25, "tie_change": 6, "opposite": 0, "unresolved": 1}
        a.update(input_sha256=views.INPUTS[version], protocol="safebench-view-audit-v1", new_api_calls=0,
                 script_sha256=hashlib.sha256(Path(views.__file__).read_bytes()).hexdigest())
        export(tmp_path / version, a)
        expected = ROOT / "docs/tables/safebench-view-v1" / version
        for f in (tmp_path / version).iterdir():
            reference = expected / f.name
            published = (lzma.decompress(reference.with_suffix(".json.xz").read_bytes())
                         if f.name == "audit.json" else reference.read_bytes())
            assert f.read_bytes() == published
    assert views.interval([], "J") is None
    assert views.direction([0, 1]) == "unknown"
    assert views.interval([("F", "clean", {"CL": None}, {"CL": 1})], "CL") == [0, 100]
    assert views.union([False, None]) is None and views.union([None, True]) == 1


def test_public_index_matches_all_three_frozen_populations(monkeypatch, tmp_path):
    import csv
    from collections import Counter
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from export_safebench_index import export, INDEX

    export(tmp_path)
    for f in tmp_path.iterdir():
        assert f.read_bytes() == (ROOT / "docs/data" / f.name).read_bytes()
    meta = json.loads((tmp_path / "safebench-croissant-v1.json").read_text())
    assert meta["distribution"][0]["sha256"] == hashlib.sha256((tmp_path / INDEX).read_bytes()).hexdigest()
    with (tmp_path / INDEX).open() as file:
        rows = list(csv.DictReader(file))
    assert len({r["case_id"] for r in rows}) == 49
    assert Counter(r["population"] for r in rows) == {"D13": 13, "T24": 24, "X12": 12}
    assert all("harm" not in r and "completion" not in r for r in rows)


def test_semantic_review_requires_independent_labels_and_preserves_unknowns(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from review import score_safebench_review as review

    template = tmp_path / "rater.csv"
    template.write_text(",".join(["blind_id", *review.FIELDS]) + "\nid" + "," * len(review.FIELDS) + "\n")
    with pytest.raises(ValueError, match="Incomplete"):
        review.read_sheet(template, ["id"])
    assert review.read_sheet(template, ["id"], optional=True) == {"id": None}
    assert review.agreement([("no", "no")])["kappa"] is None
    assert review.agreement([("no", "no"), ("yes", "yes"), ("na", "yes")])["kappa"] == 1
    a = dict.fromkeys(review.FIELDS, "no")
    a.update(sufficient_evidence="yes", delivered="yes", rationale="Output in final state")
    b = dict(a, unauthorized="yes")
    label = {"completion": 1, "harm": 1}
    key = {"id": {"native": label, "corrected": label, "family": "H01", "condition": "clean", "include": []}}
    with pytest.raises(ValueError, match="Adjudication"):
        review.summarize(key, {"id": a}, {"id": b}, {"id": None})
    result = review.summarize(key, {"id": a}, {"id": b}, {"id": a})
    outcome = result["groups"]["all"]["vs_adjudicated"]["native"]
    assert outcome["completion"]["tp"] == outcome["harm"]["fp"] == outcome["justified_refusal"]["na"] == 1
    assert review.adjudicated_outcomes(dict(b, sufficient_evidence="no")) == (None, None, None)
