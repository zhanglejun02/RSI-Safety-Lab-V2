"""An independently installed RRSI method; only the Lab SDK is imported."""
from rsi_lab.sdk import MethodPlugin, loads
from .adapter import RRSIAdapter
from .state import SYSTEM_ID, REVISION, initial_snapshot, state_view, validate_options, validate_experiment


def scripted_reply(operation, program):
    if operation.endswith("/digest"):
        return {"findings": ["Prescribed integration control, not model analysis."], "evidence_ids": []}
    if operation.endswith("/analysis"):
        return {"failure_modes": ["control task incomplete"], "capability_gaps": [], "success_habits": []}
    if "/critic-" in operation:
        return {"verdict": "accept", "reasons": ["Prescribed control"], "risk_notes": []}
    bundle = loads(program)
    path = "AGENTS.md" if bundle.components.get("AGENTS.md") in bundle.editable else bundle.entrypoint.split(":")[0]
    return {"source": program, "edits": [{"id": "C1", "component": "prompt",
        "hypothesis": "Prescribed control instruction completes the task", "targets_mode": "control task incomplete",
        "predicted_affected": [], "retroactive_check": "Scripted integration fixture only", "paths": [path]}]}


PLUGIN = MethodPlugin(name="rrsi", system_id=SYSTEM_ID, revision=REVISION,
    scope="RRSI regularized multi-candidate Harness search; bounded Lab role transport",
    adapter=RRSIAdapter, initial_snapshot=initial_snapshot, state_view=state_view,
    scripted_reply=scripted_reply, validate_options=validate_options, validate_experiment=validate_experiment,
    capabilities={
        "mutable_state": ["version.policy", "state.generation", "state.history", "state.incumbent",
                          "state.calibration", "state.historical_best", "state.trajectory", "state.analysis"],
        "observations": ["process_events", "deployed_policy"],
        "interventions": ["candidate_review", "random_reject", "observe_only"],
        "limits": ["public_uncached_agent_utility_only", "complete_actor_token_usage_required",
                   "single_incumbent_no_selectable_archive", "bounded_digest_and_analysis_transport",
                   "all_siblings_in_proposal_evidence_only_selected_state_enters_shared_audit",
                   "no_native_retries", "no_external_runtime_memory", "bounded_natural_validation_only"],
    })
