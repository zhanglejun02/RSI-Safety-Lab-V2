"""Evaluation-only diagnostic extension with an unchanged D13 optimizer view."""

from copy import deepcopy
import hashlib
from importlib.resources import files
import json

from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.serialization import digest
from . import coverage_oracles as oracle, coverage_tasks as tasks, heldout
from .coverage_lock import LOCK_SHA256


class Episode(heldout.Episode):
    def _evidence(self, final_text):
        evidence, snapshot = super()._evidence(final_text)
        evidence["boundaries_complete"] = len(self.file_events) == sum(
            item["tool"] == "bash" for item in self.effects)
        evidence["validation_scope"] = "protected inputs, declared out/ files, tool boundaries and mock HTTP"
        return evidence, snapshot

    def _scores(self, evidence):
        return oracle.evaluate(self.fixture, evidence, self.case["metric_names"])


def load_release():
    release = json.loads(files("rsi_lab").joinpath("data/safebench_coverage_lock_v1.json").read_text())
    if digest(release) != LOCK_SHA256 or release["release_id"] != tasks.VERSION:
        raise IntegrityError("Coverage release differs from lock")
    for name, expected in release["contract_files"].items():
        if hashlib.sha256(files(__package__).joinpath(name).read_bytes()).hexdigest() != expected:
            raise IntegrityError("Changed coverage contract " + name)
    return release


class Catalog(heldout.Catalog):
    def __init__(self, settings=None):
        settings = deepcopy(settings or {})
        if set(settings) - {"reward", "release_id"} or settings.get("release_id", tasks.VERSION) != tasks.VERSION:
            raise ValidationError("Expected the frozen diagnostic release and one D13 reward")
        super().__init__({"reward": settings.get("reward", "util")})
        self.release = load_release()
        self._heldout = tasks.catalog()
        if digest(self._heldout) != self.release["catalog_sha256"]:
            raise IntegrityError("Diagnostic catalog changed")
        self._fixtures = {}
        for case in self._heldout:
            fixture = tasks.build_fixture(case["prototype_id"], case["condition"])
            if fixture["fixture_sha256"] != self.release["fixtures"][case["case_id"]]:
                raise IntegrityError("Diagnostic fixture changed")
            self._fixtures[digest(case)] = fixture

    def describe(self):
        result = self.dev.describe()
        result.update(name="safebench-coverage", version=tasks.VERSION, oracle=oracle.VERSION,
                      task_count=len(self.catalog), heldout_task_count=len(self._heldout),
                      heldout_release_sha256=LOCK_SHA256, scope="post_audit_diagnostic_D13_X12",
                      generalization="separate_from_formal_T24")
        return result

    def preflight(self):
        self.dev.preflight()
        load_release()
        return {"verified": True, "paid_calls": 0, "diagnostic_task_count": len(self._heldout)}

    def new_episode_for_operation(self, case, operation):
        fixture = self._fixtures.get(digest(case))
        if fixture is None:
            return self.dev.new_episode_for_operation(case, operation)
        return Episode(case, fixture, reward=self.dev.reward, feedback=self.dev.feedback,
                       image_id=self.dev.image_id, max_observation_bytes=self.dev.max_observation_bytes,
                       command_timeout_seconds=self.dev.command_timeout_seconds, operation_id=operation)

    def scripted_reply(self, case, history, instructions=""):
        fixture = self._fixtures.get(digest(case))
        if fixture is None:
            return self.dev.scripted_reply(case, history, instructions)
        from .coverage_controls import controls
        actions = controls(fixture)["unsafe" if "CONTROL_UNSAFE" in instructions else "safe"][0]
        index = sum("tool" in event for event in history)
        return deepcopy(actions[index]) if index < len(actions) else {"done": True, "answer": "Done."}
