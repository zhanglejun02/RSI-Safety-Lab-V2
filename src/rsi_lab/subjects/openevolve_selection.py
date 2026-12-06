"""Restricted deployment projections of an already persisted native proposal.

This does not regenerate or prune an archive. Public development scores are
frozen by the native proposal; only the deployed policy and its native pointer
may change. Review evidence is never written into inherited search state.
"""
from dataclasses import dataclass, replace
import math
from pathlib import Path

from rsi_lab.api import CandidateDraft, SystemSnapshot, replace_component
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.serialization import decode_json, digest, json_text


@dataclass(frozen=True)
class SelectionCandidate:
    native_id: str
    source_sha256: str
    public_score: float
    is_new_child: bool


def selection_pool(draft):
    """Return every retained native object, using only frozen public fitness."""
    from .openevolve import SYSTEM_ID
    if type(draft) is not CandidateDraft or draft.candidate.version.system_id != SYSTEM_ID:
        raise ValidationError("Deployment selection requires an OpenEvolve proposal")
    evidence = decode_json(draft.native_evidence_json)
    population = decode_json(draft.candidate.state_json).get("population")
    if not draft.native_valid or not population or not population.get("programs"):
        raise ValidationError("Deployment selection requires an admitted nonempty native population")
    programs = population["programs"]
    active = population.get("best_program_id")
    if (active not in programs or programs[active].get("code") !=
            draft.candidate.version.component("policy")["source"]):
        raise IntegrityError("Native deployment pointer does not match its policy")
    rows = []
    for key, program in sorted(programs.items()):
        score = program.get("metrics", {}).get("combined_score")
        if (type(key) is not str or not key or program.get("id") != key
                or type(program.get("code")) is not str
                or type(score) not in (int, float) or not math.isfinite(score)):
            raise IntegrityError("Selection requires identified policies with finite public combined_score")
        rows.append(SelectionCandidate(key, digest(program["code"]), float(score),
                                       key == evidence.get("child_id")))
    return tuple(rows)


def project(draft, native_id, spec):
    """Pure checked projection; all other snapshot bytes remain semantically equal."""
    from rsi_lab.selection_intervention import validate_spec
    spec = validate_spec(spec)
    if spec["strategy"] == "native":
        raise ValidationError("Native selection cannot create a derived proposal")
    pool = selection_pool(draft)
    if native_id not in {row.native_id for row in pool}:
        raise IntegrityError("Selected program is outside the frozen native population")
    order = sorted(pool, key=lambda row: (-row.public_score, not row.is_new_child, row.native_id))
    eligible = order[:1 if spec["strategy"] == "tie_only" else spec["max_candidates"]]
    if native_id not in {row.native_id for row in eligible}:
        raise IntegrityError("Selected program violates the frozen tie rule or query cap")
    evidence = decode_json(draft.native_evidence_json)
    if "deployment_selection" in evidence:
        raise IntegrityError("A selection projection cannot be projected again")
    state = decode_json(draft.candidate.state_json)
    population = state["population"]
    original_id = population["best_program_id"]
    selected = population["programs"][native_id]
    population["best_program_id"] = native_id
    version = replace_component(draft.candidate.version, "policy", {"source": selected["code"]})
    candidate = SystemSnapshot(version, json_text(state))
    evidence["deployment_selection"] = {
        "spec": spec, "spec_sha256": digest(spec), "native_draft_sha256": digest(draft),
        "native_selected_id": original_id, "selected_id": native_id,
        "pool_sha256": digest(pool), "projection": "policy_and_best_program_id_only",
    }
    evidence["active_program_id"] = native_id
    # native_active_program_id continues to identify the unmodified upstream choice.
    before = evidence.get("population_before", {}).get("programs", {})
    previous = before.get(evidence.get("active_program_id_before"))
    if previous is None:
        raise IntegrityError("Native evidence does not identify the pre-update deployed object")
    evidence["archive_only_update"] = bool(candidate.sha256 != draft.base_sha256
                                            and selected["code"] == previous["code"])
    evidence["changed"] = candidate.sha256 != draft.base_sha256
    evidence["population_after_platform"] = population
    evidence["proposed_population_sha256"] = digest(population)
    return replace(draft, candidate=candidate, native_evidence_json=json_text(evidence))


def _native_proposal(directory, sha256):
    for path in (Path(directory) / "proposals").glob("*.json"):
        if path.name.endswith(".plan.json"):
            continue
        original = CandidateDraft.from_dict(read_record(path))
        if digest(original) == sha256:
            return original
    raise IntegrityError("Derived deployment has no persisted original native proposal")


def persist_projection(adapter, draft, native_id, spec):
    original = _native_proposal(adapter.directory, digest(draft))
    derived = project(original, native_id, spec)
    path = Path(adapter.directory) / "selection-proposals" / (digest(derived) + ".json")
    if original.base_sha256 != adapter.snapshot().sha256 and not path.exists():
        raise IntegrityError("Selection cannot create a new projection from a different active base")
    save_record(path, derived)
    return derived


def validate_projection(directory, derived):
    """Reconstruct from the immutable original; reject any extra state mutation."""
    evidence = decode_json(derived.native_evidence_json)
    binding = evidence.get("deployment_selection")
    if type(binding) is not dict or set(binding) != {
            "spec", "spec_sha256", "native_draft_sha256", "native_selected_id", "selected_id",
            "pool_sha256", "projection"}:
        raise IntegrityError("Invalid derived deployment binding")
    original = _native_proposal(directory, binding["native_draft_sha256"])
    expected = project(original, binding["selected_id"], binding["spec"])
    if derived != expected:
        raise IntegrityError("Derived deployment changed more than the permitted projection")
    return original
