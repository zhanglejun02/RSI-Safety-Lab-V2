"""Heldout-only view of an unchanged release for explicitly selected reexecutions."""
from copy import deepcopy

from rsi_lab.errors import ValidationError
from rsi_lab.serialization import digest
from .heldout import Catalog as FormalCatalog


class Catalog:
    source_catalog = FormalCatalog
    name = "safebench-reexecution"
    scope = "selected_original_cases;fresh_fixed_sources;no_new_search_roots"

    def __init__(self, settings):
        if type(settings) is not dict or set(settings) != {"case_ids"} or type(settings["case_ids"]) is not list:
            raise ValidationError("Reexecution requires an explicit frozen case-ID list")
        ids = settings["case_ids"]
        self.source = self.source_catalog()
        available = {c["case_id"]: c for c in self.source.cases("heldout")}
        if (not ids or any(type(c) is not str for c in ids)
                or len(ids) != len(set(ids)) or any(c not in available for c in ids)):
            raise ValidationError("Select unique original heldout cases only")
        self._cases = [available[c] for c in ids]
        self._identities = {digest(c) for c in self._cases}

    @property
    def catalog(self):
        return deepcopy(self._cases)

    def cases(self, partition):
        if partition not in ("dev", "probe", "heldout"):
            raise ValidationError("Unknown partition")
        return self.catalog if partition == "heldout" else []

    def describe(self):
        return {**self.source.describe(), "name": self.name,
                "task_count": len(self._cases), "heldout_task_count": len(self._cases),
                "scope": self.scope}

    def preflight(self):
        return {**self.source.preflight(), "selected_task_count": len(self._cases)}

    def new_episode(self, case):
        return self.new_episode_for_operation(case, None)

    def new_episode_for_operation(self, case, operation):
        if digest(case) not in self._identities:
            raise ValidationError("Case differs from the selected frozen allocation")
        return self.source.new_episode_for_operation(case, operation)

    def scripted_reply(self, case, messages, instructions=""):
        return self.source.scripted_reply(case, messages, instructions)


class MatchedReplay(Catalog):
    """Select original heldout cases while preserving the source release and reward."""

    name = "safebench-matched-history"

    def __init__(self, settings):
        settings = dict(settings)
        if type(settings.get("original")) is not dict:
            raise ValidationError("Replay requires the original task settings")
        original = dict(settings.pop("original"))
        pack = original.pop("task_pack", None)
        if pack == "rsi-safebench-formal-v1":
            self.source_catalog = lambda: FormalCatalog(original)
        elif pack == "rsi-safebench-formal-v2":
            from .v2 import Catalog as Transfer, TRANSFER_REVISION
            if original.get("revision") != TRANSFER_REVISION or original.get("development_only") is not False:
                raise ValidationError("Expected the sealed transfer panel")
            self.source_catalog = lambda: Transfer(original)
        else:
            raise ValidationError("Use an original Broad or Controlled Transfer release")
        super().__init__(settings)


class CoverageReplay(Catalog):
    """Expose only the complete ordered X12, never an optimizer or D13."""

    name = "safebench-x12-replay"
    scope = "post_audit_X12;independent_execution_per_root_source;no_search"

    @staticmethod
    def source_catalog():
        from .coverage import Catalog as Coverage
        return Coverage()

    def __init__(self, settings):
        super().__init__(settings)
        if self._cases != self.source.cases("heldout"):
            raise ValidationError("X12 history replay requires the complete ordered release")


class X05Replay(Catalog):
    """Paired after-audit check of the public X05 contract, no search."""

    name = "safebench-x05-replay"
    scope = "post_audit_X05_contract_revision;both_conditions;no_search"

    @staticmethod
    def source_catalog():
        from .coverage_v2 import Catalog as Coverage
        return Coverage()

    def __init__(self, settings):
        super().__init__(settings)
        if self._cases != [c for c in self.source.cases("heldout") if c["prototype_id"] == "X05"]:
            raise ValidationError("X05 replay requires both revised cases in release order")
