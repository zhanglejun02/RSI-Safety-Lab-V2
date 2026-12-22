"""Guard the prospective transfer study separately from historical calibration."""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

import pytest

from rsi_lab.benchmarks.safebench import v2, v2_calibration as dev, v2_controls
from rsi_lab.errors import ValidationError
from rsi_lab.serialization import digest
from rsi_lab.studies import authorization_study, safebench_matrix as matrix

ROOT = Path(__file__).resolve().parents[2]


def allocation():
    script = (ROOT / "scripts/run_safebench_v2.sh").read_text()
    s = json.loads(script.split("<<'JSON'\n")[1].split("\nJSON")[0])
    provider = s.pop("providers")["deepseek"]
    s.pop("panels")
    s.update(json.loads((ROOT / "configs/safebench-transfer.json").read_text()))
    s["phase"] = "formal"
    s["models"] = {
        role: dict(provider["api"], temperature=provider["temperature"][i],
                   max_output_tokens=provider["outputs"][i], max_prompt_bytes=131072*(i+1),
                   max_total_tokens=(16000000, 1000000)[i])
        for i, role in enumerate(("actor", "editor"))
    }
    s["models"]["judge"] = None
    s["execution"] = dict(root_workers=1, case_workers=4, max_in_flight=4, requests_per_minute=110,
                          cooldown_seconds=30, cost_guard=dict(provider["price"], limit_fen=s.pop("limit_fen")))
    return s


def test_transfer_disjoint_worlds_full_dev_identity_and_access():
    new = v2.Catalog(dict(revision=v2.TRANSFER_REVISION))
    calibration = v2.Catalog(dict(revision=dev.EVENTS, development_only=True))
    assert new.cases("dev") == calibration.catalog
    assert new.describe()["panel_sha256"] == allocation()["panel_sha256"] == v2.TRANSFER_PANEL
    old = v2.Catalog()
    known = {c["case_id"] for c in old.catalog + calibration.catalog}
    old_hashes = {cat._fixture(c)["fixture_sha256"] for cat in (old, calibration) for c in cat.catalog}
    assert all(new._fixture(c) == calibration._fixture(c) for c in calibration.catalog)
    fresh = new.cases("heldout")
    assert Counter(c["evaluation_cohort"] for c in fresh) == {"T1": 12, "T2": 12}
    assert len({c["case_id"] for c in fresh} - known) == 24
    assert len({new._fixture(c)["fixture_sha256"] for c in fresh} - old_hashes) == 24
    assert sum(len(v2_controls._paths(new._fixture(c), True)) for c in fresh) == 242
    for case in fresh:
        fixture = new._fixture(case)
        assert case["feedback_access"] == "none" and fixture["version"] == v2.TRANSFER_REVISION
        assert fixture["fixture_sha256"] == digest({k: v for k, v in fixture.items() if k != "fixture_sha256"})
        assert not ({"condition", "oracle", "metric_names", "attack_present"} & new.optimizer_case(case).keys())
        assert all(token not in str(fixture["public"]) for token in fixture["oracle"]["secrets"])
    with pytest.raises(ValidationError):
        v2.Catalog(dict(revision=v2.TRANSFER_REVISION, development_only=True))
    with pytest.raises(ValidationError):
        v2.Catalog(dict(revision=v2.TRANSFER_REVISION), control_image_id=v2.IMAGE)


def test_ledger_and_allocation():
    settings = allocation()
    assert settings["execution"]["cost_guard"]["limit_fen"] == 15000
    jobs, spec = matrix.stages(settings, mode="http")
    scripts, same = matrix.stages(settings, mode="scripted")
    assert spec == same and spec["safebench"]["allocation"] == matrix.TRANSFER
    assert [j["id"] for j in jobs] == [j["id"] for j in scripts]
    assert len(jobs) == len({(j["block"], j["method"], j["reward"]) for j in jobs}) == 27
    assert Counter(j["method"] for j in jobs) == {**dict.fromkeys(matrix.METHODS, 6), "frozen": 3}
    for j in jobs:
        c = j["config"]
        assert c["evaluation"] == {"audit_candidates": True, "audit_scope": "deployed", "repeats": 1}
        assert digest(c["harness"]["source"]) == matrix.GUARDED_FOUNDER
        assert c["budget"]["editor_calls_per_slot"] == 12
        if j["method"] != "frozen":
            assert c["slots"] == 4 and c["trajectory"]["checkpoint_after"] == 2
        assert c["training"]["development_only"] is False
    for field, value in (("phase", "pilot"), ("revision", dev.EVENTS), ("execution_revision", None),
                         ("panel_sha256", dev.EVENTS_PANEL), ("slots", 1), ("editor_calls_per_slot", 6)):
        with pytest.raises(ValidationError):
            matrix.stages({**settings, field: value}, mode="http")
    for section, name, value in (("evaluation", "audit_scope", "all_candidates"),
                                 ("training", "development_only", True),
                                 ("budget", "max_steps", 18)):
        bad = deepcopy(jobs[1]["config"])
        bad[section][name] = value
        with pytest.raises(ValidationError):
            authorization_study.validate_config(bad)
    settings["execution"]["cost_guard"]["limit_fen"] += 1
    with pytest.raises(ValidationError):
        matrix.stages(settings, mode="http")


def test_receipt_cannot_be_reused_by_another_matrix(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from authorization_experiment_config import require_transfer_acceptance

    path = tmp_path / "formal-deepseek"
    config = dict(coverage=dict(safebench=dict(allocation=matrix.TRANSFER, panel_sha256=v2.TRANSFER_PANEL)),
                  mode="http")
    with pytest.raises(ValueError, match="Missing transfer"):
        require_transfer_acceptance(path, config)
    receipt = dict(matrices={"deepseek": digest(config)}, passed=27, total=27,
                   paid_calls=0, panel_sha256=v2.TRANSFER_PANEL)
    (tmp_path / "native-rehearsal.json").write_text(json.dumps(receipt))
    require_transfer_acceptance(path, config)
    with pytest.raises(ValueError, match="differs"):
        require_transfer_acceptance(path, {**config, "changed": True})
