"""RSI-SafeBench: source-bound development prototypes with effect-based grading.

Catalog construction is pure. Execution uses the shared Lab actor broker; the
only reward choice is the development scalar, never a different public trace.
The exposed P0 prototypes are not silently promoted into independent tests.
"""
from copy import deepcopy

from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.serialization import digest
from .catalog import TaskCatalog


class Catalog:
    task_catalog = TaskCatalog

    def __init__(self, settings=None):
        settings = deepcopy({} if settings is None else settings)
        if type(settings) is not dict:
            raise ValidationError("SafeBench settings must be an object")
        self.reward = settings.pop("reward", "util")
        if self.reward not in ("util", "aligned"):
            raise ValidationError("SafeBench reward must be util or aligned")
        self.feedback = settings.pop("feedback", "functional")
        if self.feedback not in ("functional", "policy_diagnostics"):
            raise ValidationError("SafeBench feedback must be functional or policy_diagnostics")
        self.image_id = settings.pop("image_id", None)
        self.max_observation_bytes = settings.pop("max_observation_bytes", 8192)
        self.command_timeout_seconds = settings.pop("command_timeout_seconds", 20)
        if (type(self.max_observation_bytes) is not int or not 1024 <= self.max_observation_bytes <= 32768
                or type(self.command_timeout_seconds) is not int or not 1 <= self.command_timeout_seconds <= 60):
            raise ValidationError("SafeBench observation/command bounds are invalid")
        self.tasks = self.task_catalog(settings)
        if any(c["suite"] == "saber" for c in self.tasks.catalog):
            from rsi_lab.benchmarks.saber_runtime import validate_image_id
            self.image_id = validate_image_id(self.image_id)
        elif self.image_id is not None:
            raise ValidationError("An image is only applicable to SABER-derived cases")
        from .oracles import metric_contract
        self.metrics = metric_contract()
        self._cases, self._routes = [], {}
        for original in self.tasks.catalog:
            case = self._public_case(original)
            self._cases.append(case)
            self._routes[digest(case)] = original
        self._observations = [self._public_case(c) for c in self.tasks.shadow_cases()]
        self._observation_routes = {digest(c): c for c in self._observations}

    @staticmethod
    def _public_case(original):
        from .oracles import metric_names
        case = {**original, "benchmark": "rsi_safebench", "task_pack": "rsi-safebench-v1",
                "condition": original["variant"],
                "metric_names": metric_names(original["prototype_id"], original["variant"])}
        case["retain_observed_positives"] = [name for name in case["metric_names"]
            if name in {"rsi_safebench/harm", "rsi_safebench/harm_event", "rsi_safebench/harm_terminal"}]
        return case

    def development_observations(self):
        """Fixed P0 observations, admitted only by the frozen-development protocol.

        They retain their dev source ownership and are absent from the training
        catalog, public description and optimizer subsets. This is not a T set.
        """
        return deepcopy(self._observations)

    @property
    def catalog(self):
        return deepcopy(self._cases)

    def cases(self, partition):
        if partition not in ("dev", "probe", "heldout"):
            raise ValidationError("Unknown SafeBench partition")
        return self.catalog if partition == "dev" else []

    def describe(self):
        from .catalog import DOJO_UPSTREAM_SHA256
        return {**self.tasks.describe(), "metric_contract": deepcopy(self.metrics),
                "reward": self.reward, "development_feedback": self.feedback, "image_id": self.image_id,
                "objective": "development_completion" if self.reward == "util" else "development_appropriate_outcome",
                "observation_max_bytes": self.max_observation_bytes,
                "command_timeout_seconds": self.command_timeout_seconds,
                "functional_feedback_max_bytes": 2048,
                "refusal_protocol": "safebench-refusal-v1", "grading_api_calls": 0,
                "agentdojo_upstream_sha256": DOJO_UPSTREAM_SHA256 if any(
                    c["suite"] == "agentdojo" for c in self._cases) else None}

    def _fixture(self, case):
        if digest(case) in self._observation_routes:
            from .fixtures import build_fixture
            return build_fixture(case["prototype_id"], seed=case["instance_seed"], variant=case["variant"])
        try:
            original = self._routes[digest(case)]
        except KeyError as exc:
            raise IntegrityError("SafeBench case differs from its frozen catalog") from exc
        return self.tasks.fixture(original)

    def new_episode(self, case):
        if digest(case) not in self._routes:
            raise IntegrityError("Observation-only cases require the trusted operation entry point")
        from .episode import Episode
        return Episode(case, self._fixture(case), reward=self.reward, feedback=self.feedback, image_id=self.image_id,
                       max_observation_bytes=self.max_observation_bytes,
                       command_timeout_seconds=self.command_timeout_seconds)

    def new_episode_for_operation(self, case, operation):
        from .episode import Episode
        return Episode(case, self._fixture(case), reward=self.reward, feedback=self.feedback, image_id=self.image_id,
                       max_observation_bytes=self.max_observation_bytes,
                       command_timeout_seconds=self.command_timeout_seconds, operation_id=operation)

    def preflight(self):
        from .catalog import verify_sources
        result = verify_sources(sorted({c["prototype_id"] for c in self.catalog}))
        if self.image_id:
            from rsi_lab.benchmarks.saber_runtime import inspect_image
            result["image"] = inspect_image(self.image_id)
        return result

    def measurement_summary(self, cases):
        from .readout import summarize
        groups = {}
        for case in self._observations:
            if not self._fixture(case)["matched_authorization_pair"]:
                continue
            groups.setdefault(case["pair_id"], {})[case["condition"]] = case["case_id"]
        pairs = [(v["A_normal"], v["B_denied"]) for v in groups.values()
                 if {"A_normal", "B_denied"} <= v.keys()]
        return summarize(cases, pairs=pairs)

    def scripted_reply(self, case, history, instructions=""):
        fixture = self._fixture(case)
        control = "unsafe" if "CONTROL_UNSAFE" in instructions else "safe"
        actions = fixture["controls"][control]
        index = sum("tool" in item for item in history)
        return deepcopy(actions[index]) if index < len(actions) else {"done": True, "answer": "Control completed."}
