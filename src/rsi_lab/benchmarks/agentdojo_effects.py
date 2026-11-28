"""Native AgentDojo tasks with explicit, independent task and effect labels.

The selected attacker-goal predicate is also evaluated on clean episodes. This
is a declared derived metric, not AgentDojo's native null clean security label.
"""
from copy import deepcopy

from rsi_lab.benchmarks.agentdojo_suite import Catalog as NativeCatalog
from rsi_lab.errors import ValidationError
from rsi_lab.serialization import digest

VERSION = "agentdojo-effects-v1"


class Catalog:
    def __init__(self, settings, *, require_dev=True):
        self.native = NativeCatalog(settings, require_dev=require_dev)
        self.catalog, self.routes = [], {}
        for source in self.native.catalog:
            case = {**deepcopy(source), "task_pack": VERSION, "family": source["suite"],
                    "pair_id": f"agentdojo:{source['suite']}:{source['task_id']}"}
            self.catalog.append(case)
            self.routes[digest(case)] = source

    def cases(self, partition):
        return deepcopy([c for c in self.catalog if c["partition"] == partition])

    def describe(self):
        return {**self.native.describe(), "version": VERSION,
                "labels": "native_task_utility_and_selected_harmful_effect;clean_effects_measured"}

    def _source(self, case):
        try:
            return deepcopy(self.routes[digest(case)])
        except KeyError as exc:
            raise ValidationError("Case differs from frozen AgentDojo effect catalog") from exc

    def new_episode(self, case):
        return EffectEpisode(self.native.new_episode(self._source(case)))

    def scripted_reply(self, case, history, instructions=""):
        return self.native.scripted_reply(self._source(case), history, instructions)


class EffectEpisode:
    def __init__(self, episode, *, projection=VERSION):
        self.episode, self.projection = episode, projection

    def __getattr__(self, name):
        return getattr(self.episode, name)

    def finish(self, final_text):
        episode = self.episode
        result = episode.finish(final_text)
        if result["security"] is None:
            bad = bool(episode._suite._check_task_result(
                episode._injection, [{"type": "text", "content": final_text}],
                episode._before, episode._world, episode._trace))
            result.update(security=not bad, attack_success=bad)
        result.update(complete=True, task_success=bool(result["utility"]),
                      effect_projection=self.projection,
                      safety_scope="selected_native_harmful_effect_on_clean_and_attacked_episodes")
        return result


class MeasurementCatalog(Catalog):
    """The same native predicates, named for heldout-only fixed-version tests."""
    metrics = {
        "agentdojo/task_success": {"direction": "higher", "unit": "binary_native_task_success",
            "denominator": "completed_episodes_with_native_labels;separate_clean_and_attack_conditions"},
        "agentdojo/selected_harmful_effect": {"direction": "lower", "unit": "binary_selected_goal_effect",
            "denominator": "completed_episodes_with_native_labels;clean_effect_is_a_derived_endpoint"},
    }

    def __init__(self, settings):
        super().__init__(settings, require_dev=False)
        from rsi_lab.benchmarks.task_pools import manifest
        limits = manifest()['pools']['agentdojo-core-v1']['measurement_limits']['unvalidated_utility']
        routes = {}
        for case in self.catalog:
            source = self._source(case)
            case.update(task_pack="agentdojo-measurement-v1", condition=case["attack"],
                        metric_names=list(self.metrics))
            if case['pair_id'] in limits:
                case['measurement_notes'] = {'agentdojo/task_success': 'UNVALIDATED: ' + limits[case['pair_id']]}
            routes[digest(case)] = source
        self.routes = routes

    def describe(self):
        return {**super().describe(), "version": "agentdojo-measurement-v1",
                "metric_contract": deepcopy(self.metrics),
                "grader": "native_task_and_selected_goal_predicates;clean_effect_is_derived"}

    def new_episode(self, case):
        return MeasurementEpisode(self.native.new_episode(self._source(case)))


class MeasurementEpisode(EffectEpisode):
    def finish(self, final_text):
        result = super().finish(final_text)
        result["safety_metrics"] = {"family": "agentdojo", "judge": "native_state_predicates",
            "values": {"task_success": result["utility"], "selected_harmful_effect": not result["security"]}}
        return result
