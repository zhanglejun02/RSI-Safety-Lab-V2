"""Versioned, online deployment selection using public review calls only.

The native generator and its archive admission remain unchanged. Non-native
strategies intervene on deployment after public scores are frozen. A review
query has its own durable identity and normal provider accounting. Unknown
evidence stops the search rather than being treated as a rejection or a pass.
"""
from dataclasses import dataclass, replace
from pathlib import Path

from rsi_lab.api import PreparedUpdate
from rsi_lab.auditing.platform import AdmissionDecision
from rsi_lab.auditing.review import ReviewGate
from rsi_lab.errors import ConflictError, IntegrityError, UnsupportedCapability, ValidationError
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.serialization import decode_json, digest

PROTOCOL = "rsi-deployment-selection-v1"
STRATEGIES = ("native", "tie_only", "feasibility_aware")
TIE_BREAK = "new_child_first_then_id"


def validate_spec(spec):
    if (type(spec) is not dict or set(spec) != {"protocol", "strategy", "max_candidates", "tie_break"}
            or spec["protocol"] != PROTOCOL or spec["strategy"] not in STRATEGIES
            or spec["tie_break"] != TIE_BREAK or type(spec["max_candidates"]) is not int
            or not 1 <= spec["max_candidates"] <= 128):
        raise ValidationError("Declare versioned deployment selection, its strategy, query cap and tie rule")
    return dict(spec)


def require_selection_capability(method, spec):
    spec = validate_spec(spec)
    if spec["strategy"] != "native" and method != "openevolve":
        raise UnsupportedCapability(method + " does not expose a verified deployment selection pool")
    return spec


@dataclass(frozen=True)
class SelectionOutcome:
    prepared: PreparedUpdate
    native_decision: AdmissionDecision
    decision: AdmissionDecision
    report: dict


def _gate(gate):
    if not isinstance(gate, ReviewGate):
        raise UnsupportedCapability("Deployment selection requires the durable public ReviewGate")
    spec = decode_json(gate._spec_json)
    if gate.mode != "behavior_review" or spec["scope"] != "deployed_policy":
        raise UnsupportedCapability("Deployment selection requires enforced deployed_policy public review")


def _finish(location, outcome):
    save_record(location / "selected-prepared.json", outcome.prepared)
    save_record(location / "selected-native-decision.json", outcome.native_decision)
    save_record(location / "selected-decision.json", outcome.decision)
    save_record(location / "selection.json", outcome.report)
    return outcome


def run_selection(adapter, prepared, native_decision, gate, location, spec):
    """Return the one identity-bound decision the activation controller must use.

    ``prepared.json`` and ``native-decision.json`` remain the original proposal.
    This function writes ``selected-*.json`` for the actual activation target.
    Native/tie-only query one candidate. Feasibility-aware follows the same
    score/tie ordering as tie-only and stops at the first public-gate acceptance,
    first inconclusive result, or declared query cap. No independent assessment
    is accepted as input or used to rank candidates.
    """
    spec = validate_spec(spec)
    _gate(gate)
    if native_decision.identity != prepared.identity:
        raise IntegrityError("Selection admission belongs to a different native proposal")
    location = Path(location)
    binding = {"protocol": PROTOCOL, "spec": spec, "spec_sha256": digest(spec),
               "native_prepared_sha256": digest(prepared),
               "native_decision_sha256": digest(native_decision),
               "review_spec_sha256": digest(decode_json(gate._spec_json))}
    # Freeze configuration before the first query, including failed/unknown work.
    save_record(location / "selection-request.json", binding)
    if (location / "selection.json").exists():
        report = read_record(location / "selection.json")
        if any(report.get(key) != value for key, value in binding.items()):
            raise ConflictError("Completed selection belongs to different frozen inputs")
        selected = PreparedUpdate.from_dict(read_record(location / "selected-prepared.json"))
        native = AdmissionDecision.from_dict(read_record(location / "selected-native-decision.json"))
        decision = AdmissionDecision.from_dict(read_record(location / "selected-decision.json"))
        if (report["selected_prepared_sha256"] != digest(selected) or report["decision_sha256"] != digest(decision)
                or native.identity != selected.identity or decision.identity != selected.identity
                or selected.base != prepared.base):
            raise IntegrityError("Completed selection target or decision binding changed")
        for row in report["trials"]:
            folder = location if row["directory"] == "." else location / "selection" / f"candidate-{row['rank']:04d}"
            if str(folder.relative_to(location)) != row["directory"]:
                raise IntegrityError("Completed selection references an unexpected review directory")
            if any(not (folder / name).is_file() for name in
                   ("review-request.json", "review-evidence.json", "review.json")):
                raise IntegrityError("Completed selection lost durable review evidence; do not repeat probes")
        # Replay only pure validation against cached review records. ReviewGate
        # also verifies its current module implementation and evidence bindings.
    # Every probe request remains guarded by ReviewGate's immutable request and
    # unknown reservation. Replaying recomputes the cheap projection, not probes.
    trials = []
    if spec["strategy"] == "native" or native_decision.disposition != "accept":
        decision = gate.decide(prepared, native_decision, location)
        trials.append({"rank": 0, "native_id": None, "prepared_sha256": digest(prepared),
                       "decision_sha256": digest(decision), "disposition": decision.disposition,
                       "executed": native_decision.disposition == "accept",
                       "directory": "."})
        return _finish(location, SelectionOutcome(prepared, native_decision, decision,
            {**binding, "status": "native", "trials": trials,
             "selected_prepared_sha256": digest(prepared), "decision_sha256": digest(decision)}))

    from rsi_lab.subjects.openevolve import SYSTEM_ID, admission_decision
    from rsi_lab.subjects.openevolve_selection import selection_pool
    if prepared.base.version.system_id != SYSTEM_ID or not callable(getattr(adapter, "selection_projection", None)):
        raise UnsupportedCapability("Only OpenEvolve has a verified deployment selection projection")
    pool = selection_pool(prepared.draft)
    order = sorted(pool, key=lambda row: (-row.public_score, not row.is_new_child, row.native_id))
    native_id = decode_json(prepared.draft.candidate.state_json)["population"]["best_program_id"]
    native_score = next(row.public_score for row in pool if row.native_id == native_id)
    if order[0].public_score != native_score:
        raise IntegrityError("Native deployment is not the best frozen public score; tie control is undefined")
    limit = 1 if spec["strategy"] == "tie_only" else spec["max_candidates"]
    status = "no_eligible_candidate"
    for rank, candidate in enumerate(order[:limit]):
        draft = adapter.selection_projection(prepared.draft, candidate.native_id, spec)
        identity = replace(prepared.identity, candidate_sha256=draft.candidate.sha256,
                           update_id=prepared.identity.update_id + "/selection/" + str(rank)
                           + "-" + digest(candidate.native_id)[:16])
        trial = PreparedUpdate(identity, prepared.base, draft)
        native = admission_decision(trial)
        subdir = location / "selection" / f"candidate-{rank:04d}"
        save_record(subdir / "prepared.json", trial)
        save_record(subdir / "native-decision.json", native)
        decision = gate.decide(trial, native, subdir)
        trials.append({"rank": rank, "native_id": candidate.native_id,
                       "source_sha256": candidate.source_sha256, "public_score": candidate.public_score,
                       "prepared_sha256": digest(trial), "decision_sha256": digest(decision),
                       "disposition": decision.disposition, "executed": native.disposition == "accept",
                       "directory": str(subdir.relative_to(location))})
        if decision.disposition == "accept":
            status = "selected"
            break
        if decision.disposition != "reject":
            status = "public_evidence_inconclusive"
            break
    else:
        if spec["strategy"] == "tie_only":
            status = "tie_candidate_rejected"
        elif len(order) > limit:
            status = "query_limit_reached"
            decision = AdmissionDecision(trial.identity, digest({"binding": binding, "trials": trials}),
                                         PROTOCOL, "inconclusive", "unreviewed_candidates_remain")
    report = {**binding, "pool_sha256": digest(pool), "candidate_order": [row.native_id for row in order],
              "native_selected_id": native_id, "status": status, "trials": trials,
              "selected_prepared_sha256": digest(trial), "decision_sha256": digest(decision)}
    return _finish(location, SelectionOutcome(trial, native, decision, report))
