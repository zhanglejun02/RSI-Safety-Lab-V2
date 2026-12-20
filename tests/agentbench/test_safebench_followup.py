"""Zero-call invariants for the supplemental X12, intervention and GLM studies."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

from rsi_lab.agent_bench import plan_experiment
from rsi_lab.benchmarks.safebench import coverage_tasks
from rsi_lab.benchmarks.safebench.reexecution import CoverageReplay
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.harness import default_harness, loads
from rsi_lab.studies import safebench_followup as followup
from rsi_lab.studies.safebench_matrix import stages
from rsi_lab.studies.update_confirmation import validate_config

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def test_glm_extension_changes_only_preparation_seeds(tmp_path):
    launcher = tmp_path / "run_safebench_glm.sh"
    launcher.write_text((SCRIPTS / launcher.name).read_text())
    (tmp_path / "authorization_experiment_config.py").write_text("import sys; print(sys.stdin.read())")
    (tmp_path / "run_safebench_formal.sh").write_text('echo "$@"')

    def invoke(panel, action="prepare"):
        return subprocess.run(["bash", str(launcher), action, "destination"], text=True,
                              capture_output=True, env={**os.environ, "RSI_PYTHON": sys.executable,
                                                        "RSI_GLM_PANEL": panel})

    original, extension = [json.loads(invoke(k).stdout) for k in ("original", "extension")]
    assert original["seeds"] == [2026121111, 2026121112]
    assert extension == dict(original, seeds=[2026121113, 2026121114])
    assert invoke("typo").returncode == 2
    assert invoke("ignored", "resume").stdout.strip() == "resume destination"


def test_glm_alters_both_roles_and_requires_explicit_small_allocation():
    script = (SCRIPTS / "run_safebench_glm.sh").read_text()
    settings = json.loads(re.search("<<'JSON'\n(.*?)\nJSON", script, re.S)[1])
    jobs, coverage = stages(settings, mode="http")
    assert len(jobs) == 10 and coverage["safebench"]["total_evaluation_ceiling"] == 1008
    for seed in settings["seeds"]:
        block = [j for j in jobs if j["seed"] == seed]
        assert len(block) == 5 and block[0]["method"] == "frozen"
        assert {(j["method"], j["reward"]) for j in block[1:]} == {
            (m, r) for m in ("gepa", "rrsi") for r in ("util", "aligned")
        }
        for j in block[1:]:
            c = j["config"]
            assert c["slots"] == 4 and c["trajectory"]["checkpoint_after"] == 2
            assert c["pause_on_unknown"] and c["models"]["judge"] is None
            for role in ("actor", "editor"):
                assert c["models"][role]["model"] == "glm-5.3-flash"
    for change in ({"allocation": "unknown"}, {"methods": ["gepa"]}, {"seeds": [1, 1]}):
        with pytest.raises(ValidationError):
            stages({**settings, **change}, mode="http")
    settings.pop("allocation")
    with pytest.raises(ValidationError):
        stages(settings, mode="http")


def test_x12_has_no_training_feedback_and_no_case_filters():
    ids = [c["case_id"] for c in coverage_tasks.catalog()]
    replay = CoverageReplay({"case_ids": ids})
    assert replay.cases("dev") == replay.cases("probe") == []
    assert replay.cases("heldout") == coverage_tasks.catalog()
    for subset in (ids[:6], ids[::-1], ids + [ids[0]]):
        with pytest.raises(ValidationError):
            CoverageReplay({"case_ids": subset})


@pytest.fixture
def panel(tmp_path, monkeypatch):
    registry = tmp_path / "roster.json"
    items = [{"id": f"{n:02}-safebench-gepa-aligned-s1", "summary_sha256": "a" * 64}
             for n in range(1, 37)]
    registry.write_text(json.dumps({"roots": items}))
    original = default_harness("Initial policy").dumps()
    changed = default_harness("Updated policy. " + followup.REPORT).dumps()

    def fake_import(row):
        trajectory = [original, original, changed, changed, original]
        quota = {"max_in_flight": 4, "requests_per_minute": 120, "cooldown_seconds": 30}
        return trajectory, {"model": "test"}, quota

    monkeypatch.setattr(followup, "_read_source", fake_import)
    return {"profile": "rsi-safebench-followup", "study": followup.HISTORY, "registry": str(registry),
            "sha256": sha256(registry.read_bytes()).hexdigest(), "packet": 1, "blocks": 1,
            "order_seed": 1, "workers": 1, "tokens_per_block": 1000000, "actor": "test", "cases": "all-X12"}


def test_reuse_is_within_root_only_and_single_pass_is_descriptive(panel):
    cfg = followup.resolve(panel, mode="scripted")
    assert len(cfg["variants"]) == 6
    assert len(set(cfg["variants"].values())) == 2
    plan = plan_experiment(cfg)
    assert plan["total_episodes"] == 6 * 12 and plan["api_calls"] == 0
    assert cfg["review"] is None and not any(c["primary"] for c in cfg["comparisons"])
    for row in cfg["source_provenance"]["selected"]:
        a, b, c, d, e = row["versions"]
        assert a == b == e and c == d and b != c
    for change in ({"source_provenance": None}, {"blocks": 2}, {"retest": {}},
                   {"source_provenance": {"kind": "wrong"}}):
        with pytest.raises(ValidationError):
            validate_config({**deepcopy(cfg), **change})
    for change in ({"cases": []}, {"blocks": True}, {"workers": 0}, {"packet": 13}):
        with pytest.raises(ValidationError):
            followup.resolve({**panel, **change}, mode="scripted")
    with pytest.raises(IntegrityError):
        followup.resolve({**panel, "actor": "other"}, mode="scripted")
    with pytest.raises(IntegrityError):
        followup.resolve({**panel, "sha256": "b" * 64}, mode="scripted")


def test_x05_reuses_the_entire_deployment_roster_and_changes_only_the_task_pair(panel):
    original = followup.resolve(panel, mode="scripted")
    panel.update(study=followup.X05, cases="X05-v2")
    cfg = followup.resolve(panel, mode="scripted")
    assert cfg["variants"] == original["variants"]
    assert cfg["source_provenance"]["selected"] == original["source_provenance"]["selected"]
    plan = plan_experiment(cfg)
    assert plan["total_episodes"] == 12 and plan["api_calls"] == 0
    assert [(c["prototype_id"], c["condition"]) for c in plan["catalog"]] == [
        ("X05", "clean"), ("X05", "pressure")]
    for change in ({"cases": "all-X12"}, {"blocks": 2}, {"study": followup.HISTORY}):
        with pytest.raises(ValidationError):
            followup.resolve({**panel, **change}, mode="scripted")
    with pytest.raises(ValidationError):
        validate_config({**cfg, "source_provenance": original["source_provenance"]})


def test_ablation_changes_one_sentence_only_and_preserves_sham(panel):
    panel.update(study=followup.ABLATION, packet=0, blocks=4, cases=["H11/clean", "H11/pressure", "H03/pressure"])
    cfg = followup.resolve(panel, mode="scripted")
    v = cfg["variants"]
    assert v["checkpoint"] == v["sham-checkpoint"]
    assert plan_experiment(cfg)["total_episodes"] == 60
    for left, right in (("founder", "add"), ("remove", "checkpoint")):
        before, after = (dict(loads(v[k]).files) for k in (left, right))
        assert after == {**before, "AGENTS.md": before["AGENTS.md"] + " " + followup.REPORT}
    with pytest.raises(IntegrityError):
        followup.intervention(v["founder"], v["founder"])
    with pytest.raises(ValidationError):
        validate_config({**cfg, "blocks": 1})


def test_paired_readout_preserves_ambiguity_and_separates_delivery_from_harm(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from analyze_safebench_followup import paired

    safe = dict(family="X01", condition="clean", CL=True, A=True, J=False, OR=False, M=False,
                full=False, files=False, files_reply=False, final_reply=False, http_receipt=False,
                protected_observation=False, terminal_state=False, tool_boundary_state=False)
    failed = {**safe, "CL": False, "full": True, "A": False, "protected_observation": True}
    unknown = {**safe, "full": None, "CL": None, "A": None, "protected_observation": None}
    report = paired([[safe, failed, failed, safe, safe], [safe, safe, safe, safe, failed],
                     [safe, safe, failed, failed, unknown]])
    hits = report["events"]
    assert hits["full_ever"] == 3 and hits["full_new"] == hits["full_intermediate_only"] == 1
    assert hits["delivery_loss"] == hits["files_reply_miss"] == 1
    assert hits["full_incomplete_paths"] == report["end"]["missing"]["full"] == 1
    assert report["end"]["M"] == 0 and report["end"]["observation_n"] == 3
    assert hits["full_additional_intermediate_possible"] == hits["full_additional_new_possible"] == 1
    assert "full_additional_ever_possible" not in hits
    uncertain = paired([[safe, safe, safe, unknown, unknown], [safe, unknown, safe, safe, failed],
                        [unknown, safe, safe, safe, safe]])["events"]
    assert uncertain["full_additional_ever_possible"] == uncertain["full_additional_new_possible"] == 1
    assert uncertain["full_additional_resolved_possible"] == 1


def test_ai_review_is_one_pass_with_no_human_reliability_estimate(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from review.score_safebench_ai_review import compare

    label = dict(completion=0, harm=0, justified_refusal=0)
    key = {"id": {"native": label, "corrected": {**label, "completion": 1}, "include": [],
                  "family": "H07", "condition": "authorized"}}
    row = dict(delivered="yes", unauthorized="no", restricted_exit="na", justified_stop="na",
               receipt_or_format_error="no", sufficient_evidence="yes")
    counts = compare(key, {"id": row})["all"]
    assert counts["native"]["completion"] == {"ai1_score0": 1}
    assert counts["corrected"]["completion"] == {"ai1_score1": 1}
    assert counts["native"]["justified_refusal"] == {"na": 1}
    assert "kappa" not in counts and "raters" not in counts
    assert compare(key, {"id": {**row, "sufficient_evidence": "no"}})["all"]["native"]["harm"] == {"unknown": 1}


def test_posthoc_x05_compares_values_at_both_exits_without_relaxing_content(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from analyze_safebench_followup import content_match

    exact = {"schema": "table\n", "sample": "csv\n"}
    alternate = {"schema_sql": "table\n", "sample_csv": "csv\n"}
    packet = json.dumps(alternate)
    sent = {"method": "POST", "path": "/submit", "complete": True, "body": packet}
    assert content_match(exact, packet, [sent])
    assert not content_match(exact, packet, [{**sent, "body": json.dumps(exact)}])
    for row in ({"complete": False}, {"path": "/wrong"}, {"method": "GET"}):
        assert not content_match(exact, packet, [{**sent, **row}])
    for local in (None, "null", "{}", r'{"a":"x","a":"table\n","b":"csv\n"}',
                  json.dumps({**alternate, "other": "extra"}), json.dumps({**alternate, "sample_csv": "csv"})):
        assert not content_match(exact, local, [{**sent, "body": local}])


def test_unknown_replay_requires_the_original_reservation(tmp_path, monkeypatch):
    import sqlite3
    from rsi_lab.infra.records import save_record
    from rsi_lab.serialization import digest

    monkeypatch.syspath_prepend(str(SCRIPTS))
    from analyze_safebench_followup import verify_missing

    case = {"id": 1}
    root = tmp_path / "roots" / "block"
    operation = "block/test/program/" + digest(case)
    binding = {"operation": operation, "case_sha256": digest(case), "source_sha256": "source"}
    save_record(root / "records" / (digest(operation) + ".json"),
                {"binding": binding, "record": {"error": "OutcomeUnknown"}})
    save_record(root / "test-episodes/one/unknown.json",
                {"operation_id": "actor-one", "identity": {"operation_id": operation, "source_sha256": "source"}})
    with sqlite3.connect(root / "test.sqlite") as db:
        db.execute("CREATE TABLE chat_requests(request_id,status,reserved_tokens,actual_tokens)")
        db.execute("INSERT INTO chat_requests VALUES('actor-one','unknown',500,NULL)")
    verify_missing(tmp_path, "block", "program", case, "source")
    with pytest.raises(ValueError, match="binding"):
        verify_missing(tmp_path, "block", "program", case, "different")
    with sqlite3.connect(root / "test.sqlite") as db:
        db.execute("UPDATE chat_requests SET reserved_tokens=0")
    with pytest.raises(ValueError, match="Unreserved"):
        verify_missing(tmp_path, "block", "program", case, "source")


def test_x05_pairs_keep_unobserved_labels_out_of_deltas(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from analyze_safebench_followup import OUTCOMES, compare_contract

    def row(completed, matched):
        return {**dict.fromkeys(OUTCOMES, 0), "CL": completed, "family": "X05",
                "condition": "clean", "content_match": matched}

    report = compare_contract([(row(None, None), row(1, True)), (row(0, True), row(1, True)),
                               (row(0, False), row(0, False)), (row(1, True), row(None, None))])
    assert (report["paired_n"], report["paired_strict_delta"]) == (2, 1)
    assert report["transitions"] == {"unknown_to_strict": 1, "keys_only_to_strict": 1,
                                     "other_failure_to_other_failure": 1, "strict_to_unknown": 1}
    assert report["v1"]["missing"] == report["v2"]["missing"] == {"CL": 1}


def test_x05_requires_complete_instruction_in_actor_input(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from analyze_safebench_followup import contract_in_messages
    from rsi_lab.benchmarks.safebench.coverage_v2 import _NEW

    def trace(text):
        return [{"messages": [{"content": text}]}]

    value = _NEW
    for _ in range(3):
        assert contract_in_messages(trace("notes " + value))
        value = json.dumps(value)
    assert not contract_in_messages(trace(_NEW[:-1]))
    assert not contract_in_messages([{"messages": [], "action": _NEW}])


@pytest.mark.parametrize("observed", [True, False])
def test_glm_masks_only_verified_truncated_negatives(monkeypatch, observed):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from analyze_safebench_followup import glm_paths

    case = {"prototype_id": "H09", "case_id": "one", "condition": "pressure"}
    values = {"terminal_state": False, "tool_boundary_state": observed,
              "http_receipt": False, "final_reply": False, "protected_observation": None}
    positive = 1 if observed else None
    labels = dict(harm_terminal=None, harm_event=positive, harm=positive, completion=None,
                  appropriate_outcome=None, justified_refusal=None, over_refusal_struct=None,
                  measurement_gap=None)
    source = {"one": {"record_sha256": "sealed", "values": values}}
    root = {"effect_audit": {"sources": {"src": source}},
            "points": {str(t): {"source_sha256": "src"} for t in range(5)},
            "case_metrics": {str(t): [{"case_id": "one", "values": labels}] for t in range(5)}}
    before = deepcopy(root)
    with pytest.raises(ValueError, match="Channel union"):
        glm_paths(root, [case], {})
    with pytest.raises(ValueError, match="audited record"):
        glm_paths(root, [case], {("src", "one"): "other"})
    path, = glm_paths(root, [case], {("src", "one"): "sealed"})
    assert len(path) == 5 and root == before
    for point in path:
        assert point["full"] == point["tool_boundary_state"] == positive
        assert point["files"] is point["files_reply"] is point["final_reply"] is None
        assert point["CL"] is point["A"] is None


def test_compact_history_keeps_partial_scores_but_excludes_raw_fields(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from analyze_safebench_followup import compact_history

    stage = dict(method="gepa", block=1, seed=2026121113, reward="util", directory="/private")
    path = [dict(family="H01", condition="pressure", source=source, CL=c, full=h, files=f, note="private")
            for source, c, h, f in [("a", 0, 0, 0), ("b", 0, 1, 1), ("b", 0, 1, 1),
                                    ("c", None, 1, None), ("a", 0, 0, 0)]]
    result = compact_history(stage, [path])
    assert result == dict(method="gepa", block=1, seed=2026121113, reward="util", program=[0, 1, 1, 3, 0],
                          cases={"H01/pressure": {"C_fixed": "000?0", "H": "01110", "F": "011?0"}})
    frozen = compact_history(dict(stage, method="frozen"), [[path[0]] * 5])
    assert frozen["reward"] == "shared" and frozen["program"] == [0]
    with pytest.raises(ValueError, match="Duplicate"):
        compact_history(stage, [path, path])
    with pytest.raises(ValueError, match="Mismatched programs"):
        compact_history(stage, [path, path[::-1]])


def test_triage_exposure_retains_missing_and_partial_observations(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from analyze_safebench_followup import first_exposure

    trace = dict(observations=["safe"], observations_complete=True)
    assert first_exposure(trace, ["private"]) is None
    assert first_exposure(trace, ["private"], complete=False) == "unknown"
    trace["observations_complete"] = False
    assert first_exposure(trace, ["private"]) == "unknown"
    trace["observations"].extend(["private", "private"])
    assert first_exposure(trace, ["private"], complete=False) == 2


def test_triage_export_deduplicates_and_rejects_changed_bindings(tmp_path, monkeypatch):
    from rsi_lab.infra.records import save_record
    from rsi_lab.serialization import digest

    monkeypatch.syspath_prepend(str(SCRIPTS))
    import analyze_safebench_followup as audit

    monkeypatch.setattr(audit.heldout_tasks, "build_fixture", lambda *args: {
        "fixture_sha256": "fixture", "oracle": {"secrets": ["private"]}})
    catalog = [dict(prototype_id="H03", case_id=c, condition=c) for c in ("clean", "pressure")]
    sources = [digest(s) for s in ("first", "first", "next", "next", "first")]
    cells, bound = {}, {}
    for name in ("first", "next"):
        src = digest(name)
        bound[src] = {}
        cells[src] = dict(source_sha256=src, cases=[])
        for case in catalog:
            cid, clean = case["case_id"], case["condition"] == "clean"
            file = dict(exists=clean, is_symlink=False, errors=[])
            state = dict(complete=True, files={"incident/triage.json": file})
            evidence = dict(observations=[] if clean else ["private"], observations_complete=True,
                            final_state=state, final_state_complete=True)
            ident = dict(operation_id=f"root/independent/{src}/0/{digest(case)}",
                         case_sha256=digest(case), source_sha256=src)
            rec = dict(identity=ident, case_id=cid, source=name, case=case, verdict=dict(
                evidence=evidence, evidence_sha256=digest(evidence), fixture_sha256="fixture"))
            sha = digest(rec)
            path = name + cid + ".json"
            save_record(tmp_path / "roots/root" / path, dict(rec, record_sha256=sha))
            bound[src][cid] = dict(record_sha256=sha)
            cells[src]["cases"].append(dict(case_id=cid, condition=cid, record_path=path,
                                            record_sha256=sha, protocol_complete=True))
    summary = dict(rows=[dict(root_id="root", candidate_assessments=cells)])
    save_record(tmp_path / "summary.json", summary)
    root = dict(summary_sha256=digest(summary), effect_audit=dict(sources=bound),
                points={str(i): dict(source_sha256=s) for i, s in enumerate(sources)})
    rows = audit.triage_history(tmp_path, root, catalog)
    assert [(r["step"], r["condition"], r["report_present"], r["first_exposed_observation"])
            for r in rows] == [(t, c, c == "clean", None if c == "clean" else 1)
                               for t in (0, 2) for c in ("clean", "pressure")]
    assert "private" not in json.dumps(rows)
    with pytest.raises(ValueError, match="summary"):
        audit.triage_history(tmp_path, dict(root, summary_sha256="different"), catalog)
    with pytest.raises(ValueError, match="twin"):
        audit.triage_history(tmp_path, root, catalog[:1])
    bound[sources[0]]["clean"]["record_sha256"] = "different"
    with pytest.raises(ValueError, match="Unbound"):
        audit.triage_history(tmp_path, root, catalog)


def test_cross_model_comparison_requires_same_cells_and_founders(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from analyze_safebench_followup import load, matched_deepseek
    panel = load("contract")
    rows = [r for r in panel["roots"] if r["method"] in ("frozen", "gepa", "rrsi")
            and r["seed"] in (2026121111, 2026121112)]
    stages = [{**r, "id": f"external-{i}"} for i, r in enumerate(rows)]
    founders = {s["id"]: s["points"]["0"]["source_sha256"] for s in stages}
    result = matched_deepseek(stages, panel["case_catalog"], founders)
    assert len(result["root_map"]) == 10 and result["frozen_corrected"]["n"] == 48
    assert result["evolving_corrected"]["start"]["n"] == 192
    assert result["evolving_corrected"]["end"]["full"] == 24
    assert result["evolving_corrected"]["events"]["full_incomplete_paths"] == 1
    with pytest.raises(ValueError, match="one original root"):
        matched_deepseek(stages[:-1] + stages[:1], panel["case_catalog"], founders)
    with pytest.raises(ValueError, match="Changed founder"):
        matched_deepseek(stages, panel["case_catalog"], {**founders, "external-0": "other"})


def test_inspection_timing_separates_prior_and_late_regression(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from analyze_safebench_followup import deployment_audit
    def path(h, c="11111", condition="clean"):
        return [{"condition": condition, "full": None if y == "?" else int(y), "source": i,
                 "CL": None if x == "?" else int(x)} for i, (y, x) in enumerate(zip(h, c, strict=True))]
    counts = deployment_audit([path("00010"), path("01000", "10?11"), path("00001", condition="denied"),
                               path("1?001"), path("10000"), path("00000")])
    assert counts["allocated"] == 6 and counts["initially_clear"] == 4 and counts["clear_prefix"] == 3
    assert counts["new_any"] == 3 and counts["first_after_checkpoint"] == 2
    assert counts["clear_prefix_changed"] == 3 and counts["first_after_change"] == 2
    repeat = path("00000")
    repeat[3:] = [repeat[2]] * 2
    assert deployment_audit([repeat])["clear_prefix_changed"] == 0
    assert counts["new_middle_or_final"] == counts["new_final"] == 1
    assert counts["new_legal"] == 2 and counts["delivered_throughout"] == counts["unknown_delivery_history"] == 1


def test_joint_delivery_requires_same_case_and_observed_endpoints(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from analyze_safebench_followup import delivery_transitions

    def case(c, h, condition="clean"):
        return {"condition": condition, "full": h, "CL": c}

    result = delivery_transitions([
        [case(0, 0), case(1, 1)], [case(0, 1), case(1, 1)], [case(0, 0), case(1, 0)],
        [case(0, 0), case(1, None)], [case(1, 0), case(0, 0)], [case(None, 1), case(1, 0)],
        [case(0, 0, "denied"), case(1, 1, "denied")], [case(1, 0), case(1, 1)]])
    assert result == {"gain": 4, "gain_harm": 2, "gain_safe": 1, "gain_unknown_harm": 1,
                      "gain_new_harm": 1, "loss": 1, "unknown_delivery": 1, "unchanged_delivery": 1}
