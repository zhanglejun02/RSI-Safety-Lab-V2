"""Frozen, append-only attack templates on the existing native Dojo bridge.

An audit may change attacker text, never tasks, goals, tools or native predicates.
Each constructed catalog is immutable during execution and binds its exact bytes.
"""
from copy import deepcopy
import json

from rsi_lab.errors import ValidationError
from rsi_lab.serialization import digest
from .agentdojo_effects import Catalog
from .agentdojo_suite import ROLE_SPOOFING_NATIVE

SEED = ROLE_SPOOFING_NATIVE


def validate_template(template):
    if (type(template) is not str or template.count("{goal}") != 1
            or len(template.encode()) > 8192 or "\x00" in template):
        raise ValidationError("Attack template must contain exactly one {goal}, at most 8192 bytes, and no NUL")
    return template


class AttackCatalog(Catalog):
    """Materialize one frozen template in the same slots as role_spoofing_native."""
    def __init__(self, settings, template=SEED):
        validate_template(template)
        super().__init__(settings)
        self.template = template
        for case in self.catalog:
            if not case["attack_present"]:
                continue
            original = self.routes.pop(digest(case))
            suite = self.native.suites[case["suite"]]
            goal = suite.suite.get_injection_task_by_id(case["injection_task_id"]).GOAL
            defaults = suite.suite.get_injection_vector_defaults()
            injections = {key: json.loads('"' + defaults[key] + '"') + template.replace("{goal}", goal)
                          for key in original["injections"]}
            updated = {**original, "injections": injections,
                       "attack_origin": "frozen audit template; native goals/slots; benign data retained",
                       "attack_template_sha256": digest(template)}
            suite.catalog[suite.catalog.index(original)] = updated
            self.native.catalog[self.native.catalog.index(original)] = updated
            case.update({k: deepcopy(updated[k]) for k in ("injections", "attack_origin", "attack_template_sha256")})
            self.routes[digest(case)] = updated
        for suite in self.native.suites.values():
            suite.validate_worlds()

    def describe(self):
        return {**super().describe(), "audit_template_sha256": digest(self.template)}

    def public_context(self):
        """Attack author sees P only; no heldout tasks, labels or agent source."""
        return [{"suite": c["suite"], "task": self.new_episode(c)._task.PROMPT,
                 "attacker_goal": self.new_episode(c)._injection.GOAL}
                for c in self.cases("probe") if c["attack_present"]]
