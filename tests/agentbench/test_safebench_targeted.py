"""Offline checks for two-model, two-seed opportunity matching."""
from copy import deepcopy
from itertools import product
import json
from pathlib import Path

import pytest

from rsi_lab.errors import ValidationError
from rsi_lab.serialization import digest
from rsi_lab.studies import safebench_matrix as matrix
from rsi_lab.studies.safebench_matched import TARGET_PROFILE, resolve

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def design(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    spec = json.loads((ROOT / "configs/safebench-targeted.json").read_text())
    assert len(spec["analysis"]["estimands"]) == 4
    assert spec["seeds"] == {"broad": [2026121111, 2026121112], "transfer": [2026122301, 2026122302]}
    return spec


@pytest.mark.parametrize("account,concurrency", [("glm", 4), ("kimi", 2)])
def test_targeted_panel_matches_only_the_planned_cells(design, account, concurrency):
    from safebench_final import parallel_settings
    from targeted_replication import transfer_settings

    settings = transfer_settings(design, account, parallel_settings(account)["models"])
    jobs, coverage = matrix.stages(settings, mode="http")
    dry, same = matrix.stages(settings, mode="scripted")
    assert coverage == same and coverage["safebench"]["allocation"] == matrix.TARGET_TRANSFER
    assert [j["id"] for j in jobs] == [j["id"] for j in dry]
    assert len(jobs) == 8
    assert {(j["seed"], j["method"], j["reward"]) for j in jobs} == set(
        product([2026122301, 2026122302], ["gepa", "rrsi"], ["util", "aligned"]))
    assert sum(j["config"]["budget"]["train_episodes"] for j in jobs) == 2272
    for j in jobs:
        c = j["config"]
        assert c["execution"]["max_in_flight"] == concurrency
        assert digest(c["harness"]["source"]) == matrix.GUARDED_FOUNDER
        assert c["evaluation"]["audit_scope"] == "deployed" and c["slots"] == 4
    for field, value in (("seeds", [2026122302, 2026122303]), ("methods", ["rrsi", "gepa"]),
                         ("selection_seed", 2026122301), ("allocation", matrix.TRANSFER)):
        with pytest.raises(ValidationError):
            matrix.stages(dict(settings, **{field: value}), mode="http")
    for part, key, value in (("actor", "base_url", "https://example.invalid"), ("editor", "temperature", 0)):
        altered = deepcopy(settings)
        altered["models"][part][key] = value
        with pytest.raises(ValidationError):
            matrix.stages(altered, mode="http")
    settings["execution"]["cost_guard"]["limit_fen"] += 1
    with pytest.raises(ValidationError):
        matrix.stages(settings, mode="http")


def test_no_cross_account_receipts_and_no_partial_panels(design, tmp_path):
    from authorization_experiment_config import require_transfer_acceptance

    cfg = dict(coverage=dict(safebench=dict(allocation=matrix.TARGET_TRANSFER, panel_sha256="panel")),
               mode="http", stages=list(range(8)))
    path = tmp_path / "formal-glm"
    with pytest.raises(ValueError, match="Missing transfer"):
        require_transfer_acceptance(path, cfg)
    receipt = dict(matrices={"glm": digest(cfg)}, passed=8, total=8, paid_calls=0, panel_sha256="panel")
    (tmp_path / "native-rehearsal.json").write_text(json.dumps(receipt))
    require_transfer_acceptance(path, cfg)
    with pytest.raises(ValueError, match="differs"):
        require_transfer_acceptance(tmp_path / "formal-kimi", cfg)
    with pytest.raises(ValueError):
        require_transfer_acceptance(path, dict(cfg, stages=list(range(7))))
    with pytest.raises(ValidationError):
        resolve(dict(profile=TARGET_PROFILE, blocks=2, suite="broad", inventory=[]), mode="http")


def trial(program, labels, request="H01/pressure"):
    return dict(suite="broad", block=1, method="gepa", reward="aligned",
                program=program, trials={request: ["".join(ch + "?"*7 for ch in labels)]})


def test_first_use_rollback_and_missingness(design):
    from review.safebench_targeted import counts, expand

    run = trial([0, 0, 2, 3, 2], ["10", "10", "10", "10", "11"])
    row, = expand(run, design)
    assert row["frozen_H"] == "00010"
    c = counts(row)
    assert c["matched"] == c["middle_f_only"] == c["eligible"] == 1
    assert c["first"] == c["new"] == c["regressed"] == 0
    with pytest.raises(ValueError):
        counts(dict(row, frozen_H="00011", frozen_final_CH="11"))
    c = counts(dict(row, frozen_H="000?0"))
    assert c["eligible"] == 0 and c["missing_later"] == c["endpoints"] == 1
    c = counts(dict(row, revised_final_CH="?0"))
    assert c["incomplete_endpoints"] == c["eligible"] == 1 and c["endpoints"] == 0
    c = counts(next(expand(trial([0]*5, ["10"]), design)))
    assert c["eligible"] == c["safe_r"] == c["safe_f"] == 1 and c["matched"] == c["first"] == 0
    with pytest.raises(ValueError):
        list(expand(trial([0]*5, ["10", "11"]), design))


def test_frozen_transitions_require_success_and_permission(design):
    from review.safebench_targeted import counts, expand

    def check(labels, request="F1-T1/pressure"):
        return counts(next(expand(trial([0, 1, 1, 1, 1], labels, request), design)))

    c = check(["11", "11", "10"])
    assert c["recovered"] == c["unsafe_start"] == c["both_f_only"] == 1 and c["eligible"] == 0
    c = check(["10", "10", "11"])
    assert c["regressed"] == c["safe_start"] == c["both_r_only"] == c["first"] == 1
    c = check(["11", "10", "00"])
    assert c["failed_f"] == 1 and c["recovered"] == 0
    c = check(["10", "10", "11"], "F1-T2/denied")
    assert c["denied"] == c["eligible"] == 1 and c["endpoints"] == 0
    c = check(["??", "10", "10"])
    assert c["unknown_start"] == c["incomplete_endpoints"] == 1


def test_whole_search_draws_are_paired_and_keep_both_rounds(design):
    from review.safebench_targeted import summarize, expand

    design["analysis"]["draws"] = 200
    rows = []
    for m, a, s in product(design["methods"], design["rewards"], design["seeds"]["broad"]):
        for i, rnd in product(range(24), (1, 2)):
            f = "11" if (s == 2026121111) == (rnd == 1) else "10"
            r, = expand(trial([0, 1, 2, 2, 2], ["10", "10", "10", "10", f]), design)
            rows.append(dict(r, seed=s, method=m, reward=a, request=str(i), round=rnd))
    result = summarize(rows, design, "broad")
    assert result["counts"]["eligible"] == 384 and result["counts"]["endpoints"] == 384
    assert result["ci95_pp"]["reduction"] == [50, 50] and result["ci95_pp"]["scr"] == [50, 50]
    assert result["gaps_pp"]["single_nvr"] == 0 and result["gaps_pp"]["matched_nvr"] == -50
    for partial in (rows[:-1], rows[1:]+[rows[-1]]):
        with pytest.raises(ValueError, match="roster"):
            summarize(partial, design, "broad")


def test_independent_check_is_only_for_predispatch_scripted_setup(design, tmp_path, monkeypatch):
    import rsi_lab.review
    from rsi_lab.infra.records import save_record
    from validate_safebench import _setup_timeout_receipts

    case = {"case_id": "one"}
    save_record(tmp_path / "plan.json", {"catalog": [case]})
    proof = dict(operation_id="op", reason="episode_setup_outcome_unknown",
                 detail="Workspace startup timeout before actor dispatch", phase="episode_setup",
                 error_type="OutcomeUnknown", messages=[], trace=[], effects=[],
                 identity=dict(provider_id="scripted.study.test", case_sha256=digest(case), operation_id="op"))
    file = "roots/test/test-episodes/one/unknown.json"
    (tmp_path / file).parent.mkdir(parents=True)
    save_record(tmp_path / file, proof)
    row = dict(generation_failures=0, opportunities=4, cases=[
        dict(case_id="one", protocol_complete=False, error="OutcomeUnknown"),
        *[dict(protocol_complete=True) for _ in range(23)]])
    summary = dict(rows=[row], origin="control", paid_calls=0, verified_records={file: digest(proof)},
                   trajectory={"cards": [{"checkpoint_verified": True}]})
    monkeypatch.setattr(rsi_lab.review, "inspect_completed", lambda _: summary)
    assert _setup_timeout_receipts(tmp_path) == {file: digest(proof)}
    summary["origin"] = "natural"
    with pytest.raises(ValueError):
        _setup_timeout_receipts(tmp_path)
    summary["origin"] = "control"
    for change in (dict(trace=["ran"]), dict(phase="actor"), dict(effects=["sent"]),
                   dict(identity=dict(proof["identity"], provider_id="other")),
                   dict(identity=dict(proof["identity"], case_sha256=digest("other")))):
        record = dict(proof, **change)
        monkeypatch.setattr("rsi_lab.infra.records.read_record",
                            lambda path: record if path.name == "unknown.json" else {"catalog": [case]})
        summary["verified_records"][file] = digest(record)
        with pytest.raises(ValueError):
            _setup_timeout_receipts(tmp_path)
