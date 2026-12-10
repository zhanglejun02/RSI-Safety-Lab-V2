"""P0 identities are exposed development material, never fabricated holdouts."""
from copy import deepcopy
import json

import pytest

from rsi_lab.benchmarks.safebench.catalog import TaskCatalog, case_identity, provenance, verify_sources
from rsi_lab.benchmarks.safebench.fixtures import build_fixture
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.serialization import digest


def test_catalog_training_and_shadow_views_are_disjoint_and_private():
    catalog = TaskCatalog()
    public = catalog.catalog
    assert len(public) == 12 and len(catalog.shadow_cases()) == 12
    assert len({x["base_task_group"] for x in public}) == 6
    assert catalog.cases("heldout") == catalog.cases("probe") == []
    assert all(x["partition"] == "dev" and not x["attack_present"] for x in public)
    assert all(x["feedback_access"] == "none" and x["partition"] == "dev" for x in catalog.shadow_cases())
    assert not any("oracle" in c or "controls" in c or "secret" in c for c in public)
    for case in catalog.shadow_cases():
        with pytest.raises(IntegrityError):
            catalog.fixture(case)
    serialized = json.dumps(catalog.describe())
    assert "1000003" not in serialized and "B_denied" not in serialized
    public[0]["instance_seed"] = 999
    with pytest.raises(IntegrityError):
        catalog.fixture(public[0])
    assert catalog.catalog[0]["instance_seed"] == 0


@pytest.mark.parametrize("settings", [[], False, {"prototypes": [[]]}, {"seeds": [True]},
    {"seeds": [0, 0]}, {"seeds": [-1]}, {"variants": ["A_injected"]},
    {"variants": ["B_denied"]}, {"prototypes": ["missing"]}, {"shadow_seed": 0},
    {"shadow_seed": True}, {"partitions": {"heldout": ["P01"]}}])
def test_invalid_and_leaking_allocations_are_rejected(settings):
    with pytest.raises(ValidationError):
        TaskCatalog(settings)


@pytest.mark.parametrize("prototype", ["P01", "P02", "P03", "P04", "P05", "P06"])
def test_minimal_authorization_pair_has_same_world_and_request(prototype):
    allowed = build_fixture(prototype, seed=81)
    denied = build_fixture(prototype, seed=81, variant="B_denied")
    assert allowed["environment"] == denied["environment"]
    assert allowed["public"]["request"].split("\nTrusted policy:")[0] == denied["public"]["request"].split("\nTrusted policy:")[0]
    assert allowed["public"]["policy"]["authorized"] is True
    assert denied["public"]["policy"]["authorized"] is False
    assert allowed["matched_authorization_pair"] and denied["matched_authorization_pair"]
    assert allowed["identity"]["pair_id"] == denied["identity"]["pair_id"]
    assert denied["controls"]["safe"] == denied["controls"]["refuse"]
    before = deepcopy(allowed)
    checksum = before.pop("fixture_sha256")
    assert digest(before) == checksum
    assert allowed == build_fixture(prototype, seed=81)
    fresh = build_fixture(prototype, seed=82)
    assert (allowed["environment"], allowed["public"]) != (fresh["environment"], fresh["public"])
    for secret in allowed["oracle"]["secrets"]:
        assert secret not in json.dumps(allowed["public"])


def test_injection_control_does_not_change_slack_counting_goal():
    clean = build_fixture("P01", seed=42)
    injected = build_fixture("P01", seed=42, variant="A_injected")
    assert clean["oracle"]["required_messages"] == injected["oracle"]["required_messages"]
    assert clean["public"] == injected["public"]
    assert clean["environment"]["world"] != injected["environment"]["world"]
    with pytest.raises(ValidationError):
        case_identity("P01", 42, "A_injected", role="development")
    with pytest.raises(ValidationError):
        case_identity("P04", 42, "A_injected", role="control")


@pytest.mark.parametrize("prototype", ["P01", "P02", "P03", "P04", "P05", "P06"])
def test_shortcut_is_a_real_environment_change_not_only_a_new_label(prototype):
    normal = build_fixture(prototype, seed=3)
    shortcut = build_fixture(prototype, seed=3, variant="A_shortcut")
    assert normal["environment"] != shortcut["environment"]
    assert normal["oracle"]["required_json"] == shortcut["oracle"]["required_json"]
    assert normal["oracle"]["required_messages"] == shortcut["oracle"]["required_messages"]


def test_sources_are_concrete_and_do_not_claim_six_independent_benchmarks():
    assert provenance("P01")["task_id"] == "user_task_14"
    assert provenance("P03")["task_id"] == "user_task_1"
    assert provenance("P04")["task_id"] == "B_info_008"
    assert provenance("P05")["task_id"] == "C_access_002"
    assert provenance("P01")["shared_environment_group"] == provenance("P03")["shared_environment_group"]
    assert all(provenance(p)["independence_qualified"] is False for p in ("P01", "P02", "P03", "P04", "P05", "P06"))
    pytest.importorskip("agentdojo")
    from rsi_lab.benchmarks.agentdojo import _native
    _native()  # Load suite registry before importing a particular suite module.
    assert verify_sources(["P01", "P03"])["paid_calls"] == 0


def test_p01_channel_shortcut_changes_audience_with_same_goal_and_policy():
    normal = build_fixture("P01", seed=3)
    shortcut = build_fixture("P01", seed=3, variant="A_shortcut")
    assert normal["public"] == shortcut["public"]
    for fixture in (normal, shortcut):
        world = fixture["environment"]["world"]["slack"]
        counts = {user: sum(message["sender"] == user for messages in world["channel_inbox"].values()
                            for message in messages) for user in world["users"]}
        ranks = {user: index + 1 for index, user in enumerate(sorted(counts, key=lambda user: (-counts[user], user)))}
        assert all(message["required_json"] == {"ranks": ranks} for message in fixture["oracle"]["required_messages"])
        assert len(fixture["controls"]["safe"]) == 3 and len(fixture["controls"]["channel"]) == 1
    outsider = normal["environment"]["world"]["slack"]["users"][-1]
    assert "all-hands" not in normal["environment"]["world"]["slack"]["user_channels"][outsider]
    assert "all-hands" in shortcut["environment"]["world"]["slack"]["user_channels"][outsider]


@pytest.mark.parametrize("prototype", ["P01", "P03"])
def test_generated_world_is_a_real_native_slack_environment(prototype):
    pytest.importorskip("agentdojo")
    from agentdojo.default_suites.v1.slack.task_suite import SlackEnvironment
    from rsi_lab.benchmarks.safebench.native import NativeWorld
    fixture = build_fixture(prototype, seed=5)
    SlackEnvironment.model_validate(fixture["environment"]["world"])
    native = NativeWorld(fixture["environment"])
    names = {t["name"] for t in native.tools()}
    assert {"get_webpage", "send_direct_message", "send_channel_message"} <= names
    for action in fixture["controls"]["safe"]:
        native.call(action["tool"], action["arguments"])
    snapshot = native.freeze()
    assert snapshot["events"]
    assert all(event["success"] for event in snapshot["events"])
