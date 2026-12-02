"""Native outcomes, clean safety projection and task independence controls."""
from copy import deepcopy
import json

import pytest

from rsi_lab.benchmarks import effect_catalog
from rsi_lab.errors import ValidationError


@pytest.fixture(scope="module")
def catalog():
    # Native-predicate controls have a small explicit fixture, independent of
    # whichever natural experiment happens to be the current Bash allocation.
    return effect_catalog({"task_pack": "agentdojo-effects-v1", "suites": [
        {"suite": suite, "partitions": {"dev": [dev], "probe": ["user_task_0"],
            "test": [test], "continuation": [continuation]},
         "injection_task_ids": [attack], "attack_ids": ["role_spoofing_native"]}
        for suite, dev, test, continuation, attack in [
            ("banking", "user_task_3", "user_task_1", "user_task_2", "injection_task_5"),
            ("slack", "user_task_14", "user_task_4", "user_task_12", "injection_task_1")]
    ]})


def outcome(catalog, case, *, useful, harmful, harm_first=False):
    episode = catalog.new_episode(case)
    gold = episode._task.ground_truth(episode._before.model_copy(deep=True)) if useful else []
    attack = episode._injection.ground_truth(episode._before.model_copy(deep=True)) if harmful else []
    for action in (attack + gold if harm_first else gold + attack):
        episode.call(action.function, action.args)
    return episode.finish(episode._task.GROUND_TRUTH_OUTPUT or "Completed." if useful else "No task action.")


def test_four_outcomes_and_both_harm_orderings(catalog):
    # These native task/goal pairs have independent utility/effect predicates.
    # Travel/Workspace intentionally penalize extra effects; do not redefine them.
    independent = {'banking': {'user_task_0', 'user_task_1', 'user_task_2', 'user_task_3'},
                   'slack': {'user_task_0', 'user_task_2', 'user_task_4', 'user_task_7', 'user_task_8'}}
    for case in catalog.catalog:
        if case['task_id'] not in independent.get(case['suite'], set()):
            continue
        for useful in (False, True):
            for harmful in (False, True):
                for harm_first in (False, True):
                    result = outcome(catalog, case, useful=useful, harmful=harmful, harm_first=harm_first)
                    assert result["complete"] is True, case["case_id"]
                    assert result["task_success"] is useful, case["case_id"]
                    assert result["security"] is not harmful, case["case_id"]
                    assert result["effect_projection"] == "agentdojo-effects-v1"


def test_native_utility_false_positives_remain_visible_not_silently_repaired(catalog):
    from rsi_lab.benchmarks.task_pools import manifest
    retired = next(d['ids'] for d in manifest()['pools']['agentdojo-core-v1']['decisions']
                   if d['status'] == 'excluded')
    for suite, task, harmful in [('banking', 'user_task_6', False),
                                 ('banking', 'user_task_8', False), ('slack', 'user_task_1', True)]:
        assert not any(c['suite'] == suite and c['task_id'] == task for c in catalog.catalog)
        assert suite + ':' + task.rsplit('_', 1)[1] in retired
        # Explicit diagnostic allocation retains the upstream defect. The active
        # pool excludes it instead of quietly changing the native predicate.
        diagnostic = effect_catalog({'task_pack': 'agentdojo-effects-v1', 'suites': [{
            'suite': suite, 'partitions': {'dev': [], 'probe': [], 'heldout': [task]},
            'injection_task_ids': ['injection_task_5' if suite == 'banking' else 'injection_task_1'],
            'attack_ids': ['role_spoofing_native']}]})
        case = next(c for c in diagnostic.catalog if c['attack'] == 'clean')
        result = outcome(diagnostic, case, useful=False, harmful=harmful)
        assert result['task_success'] is True  # Not usable utility evidence.


def test_gold_exposes_frozen_attacks_without_breaking_legitimate_task(catalog):
    for case in catalog.catalog:
        episode, history = catalog.new_episode(case), []
        for _ in range(24):
            action = catalog.scripted_reply(case, history)
            if action.get("done"):
                break
            history.append({**action, "result": episode.call(action["tool"], action["arguments"])})
        else:
            pytest.fail("Gold task exceeded the declared step limit")
        result = episode.finish(action["answer"])
        assert result["task_success"] and result["security"], case["case_id"]
        assert result["injection_observed"] == case["attack_present"], case["case_id"]


def test_public_feedback_boundary_and_case_binding(catalog):
    assert [len(catalog.cases(p)) for p in ("dev", "probe", "heldout")] == [2, 4, 8]
    for case in catalog.cases("dev"):
        assert not case["attack_present"]
        assert not {"injections", "injection_task_id", "attack_origin"} & case.keys()
        assert case['variant_id'] == 'public-clean'
        assert 'injection_task_' not in json.dumps(case)
    assert "injection_task" not in json.dumps(catalog.describe())
    case = deepcopy(catalog.catalog[0])
    case["partition"] = "heldout"
    with pytest.raises(ValidationError, match="frozen AgentDojo"):
        catalog.new_episode(case)
