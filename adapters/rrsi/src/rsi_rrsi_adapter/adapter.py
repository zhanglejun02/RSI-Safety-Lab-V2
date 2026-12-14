"""One RRSI round per proposal; native selection precedes Lab snapshot admission."""
from copy import deepcopy
from dataclasses import replace

from rsi_lab.sdk import (
    ActivationCommand, CandidateDraft, Capabilities, ExecutionReceipt,
    IntegrityError, LocalSystemAdapter, ModelResponseValidationError, OutcomeUnknown,
    SystemDescriptor, UnsupportedCapability, ValidationError, decode_json, digest,
    json_text, read_record, replace_component, save_record, validate_update,
)
from .measurement import measure, representatives
from .proposal import analyze, screen
from .state import SYSTEM_ID, REVISION, InheritedHistory, Options, check
from .vendor.calibrate import calibrate
from .vendor.evaluate import EvalResult
from .vendor.history import exploration, stall_flag
from .vendor.schedule import edit_budget
from .vendor.selection import Candidate, select_round


class RoundProvider:
    """All role calls share the supplied durable provider and explicit slot cap."""
    def __init__(self, provider, cap):
        self.provider, self.cap, self.calls = provider, cap, 0
        self.origin = provider.origin

    def generate(self, operation, messages):
        if self.calls >= self.cap:
            # SDK exposes operational errors; no request has been dispatched here.
            from rsi_lab.sdk import BudgetExceeded
            raise BudgetExceeded("RRSI role-call budget exhausted")
        self.calls += 1
        return self.provider.generate(operation, messages)


class RRSIAdapter(LocalSystemAdapter):
    parallel_public_tasks = True

    def __init__(self, directory, provider, initial_snapshot):
        check(initial_snapshot)
        self.provider = provider
        super().__init__(directory, initial_snapshot)

    def describe(self):
        protocol = self.snapshot().version.component("task_contract")["tool_protocol"]
        return SystemDescriptor(SYSTEM_ID, "RRSI under the Lab executable Harness contract",
            Capabilities(True, True, True, True, True, (protocol,), ("policy",)),
            "https://github.com/google-research/rrsi", REVISION)

    def fork(self, snapshot, directory):
        return type(self)(directory, self.provider, snapshot)

    def run_task(self, task, tools, operation_id):
        snapshot = self.snapshot()
        if task.tool_protocol != snapshot.version.component("task_contract")["tool_protocol"]:
            raise ValidationError("RRSI task protocol differs from its frozen contract")
        result = tools.call("execute_program", snapshot.version.component("policy"), operation_id)
        return ExecutionReceipt(task.task_id, snapshot.version.sha256, result["complete"],
                                json_text({"runtime": "isolated_harness", "execution": result}))

    @staticmethod
    def _trial(base, source, child_id):
        state = check(base)
        state.update(active_id=child_id, active_source_sha256=digest(source), incumbent=None)
        return replace(base, version=replace_component(base.version, "policy", {"source": source}),
                       state_json=json_text(state))

    def propose(self, operation_id, evaluator):
        if type(operation_id) is not str or not operation_id:
            raise ValidationError("RRSI requires a nonempty operation identity")
        base = self.snapshot()
        state = check(base)
        cfg, t = Options(**state["config"]), state["generation"]
        if getattr(evaluator.task_package, "cache_rollouts", False):
            raise UnsupportedCapability("RRSI requires public_rollout_cache=false")
        if t >= cfg.T:
            raise UnsupportedCapability("RRSI exhausted its frozen search horizon T")
        directory = self.directory / "proposals" / digest(operation_id)
        request = {"operation_id": operation_id, "base_sha256": base.sha256,
                   "public_plan_sha256": digest(evaluator.plan), "role_call_cap": evaluator.editor_calls_per_slot}
        save_record(directory / "request.json", request)
        if (directory / "draft.json").exists():
            return CandidateDraft.from_dict(read_record(directory / "draft.json"))
        if (directory / "intent.json").exists():
            raise OutcomeUnknown("Interrupted RRSI proposal cannot be restarted or resent")
        save_record(directory / "intent.json", request)
        provider = RoundProvider(self.provider, evaluator.editor_calls_per_slot)
        parent_source = base.version.component("policy")["source"]
        incumbent = state["incumbent"] or measure(evaluator, base, operation_id + "/baseline", cfg.k, provider.origin)
        if not incumbent["valid"]:
            save_record(directory / "invalid-baseline.json", incumbent)
            raise ModelResponseValidationError("RRSI baseline lacks complete public scores/token costs")
        inc = EvalResult.from_json(incumbent["evaluation"])
        if state["calibration"] is None:
            state["calibration"] = (calibrate([inc], z=cfg.delta_z) if cfg.delta is None else
                                     {"delta": cfg.delta, "method": "explicit_frozen_band"})
            state["historical_best"], state["trajectory"] = inc.S, [inc.S]
        delta = state["calibration"]["delta"]
        history = InheritedHistory(state["history"])
        explore = exploration(t, stall_flag(state["trajectory"], t, cfg.w, delta), history.tried(), cfg.m_draft)
        traces = representatives(incumbent, cfg)
        analysis = analyze(provider, operation_id, traces, state["analysis"])
        context = {"round": t, "edit_budget": edit_budget(t, cfg.T, cfg.b_min, cfg.b_max),
                   "exploration": explore, "prune": history.prune_set(t, cfg.n_prune),
                   "history": history.render(), "analysis": analysis, "traces": traces,
                   "score": inc.S, "cost": inc.C, "historical_best": state["historical_best"], "delta": delta}
        save_record(directory / "context.json", context)
        candidates, records = [], []
        for index in range(cfg.m):
            variant = str(index)
            operation = operation_id + "/candidate-" + variant
            reserved = bool(explore["sigma"] and explore["untried"] and index >= cfg.m - cfg.m_draft)
            try:
                record = screen(provider, operation, parent_source,
                    base.version.component("task_contract")["text"], deepcopy(context), cfg, reserved)
            except ModelResponseValidationError as exc:
                record = {"source": None, "edits": [], "failure": "invalid_model_response", "detail": str(exc)}
            child_id = "candidate-" + digest({"operation": operation, "source": record["source"]})[:24]
            record.update(variant=variant, child_id=child_id, parent_id=state["active_id"], measurement=None)
            candidate = Candidate(variant, record["edits"], gate_failure=record["failure"],
                                  detail=record.get("detail", ""))
            if not record["failure"] and cfg.smoke_n:
                smoke_ids = [r["task_id"] for r in traces][:cfg.smoke_n]
                smoke = evaluator.subset(smoke_ids).evaluate(
                    self._trial(base, record["source"], child_id), operation + "/smoke")
                record["smoke"] = smoke
                if smoke["complete"] is not True:
                    candidate.gate_failure = record["failure"] = "smoke_failed"
            candidates.append(candidate)
            records.append(record)
            save_record(directory / f"candidate-{index}-screen.json", record)
        # Freeze all sibling proposals before full measurements/selection.
        for candidate, record in zip(candidates, records):
            if candidate.gate_failure is None:
                record["measurement"] = measure(evaluator,
                    self._trial(base, record["source"], record["child_id"]),
                    operation_id + "/candidate-" + candidate.variant + "/measure", cfg.k, provider.origin)
                if record["measurement"]["valid"]:
                    candidate.ev = EvalResult.from_json(record["measurement"]["evaluation"])
                else:
                    candidate.gate_failure = "incomplete_measurement"
            record["failure"] = candidate.gate_failure
        winner, decisions = select_round(candidates, inc, state["historical_best"], delta,
                                         cfg, history.incumbent_component_counts())
        selected = next((r for c, r in zip(candidates, records) if c is winner), None)
        for candidate, record, decision in zip(candidates, records, decisions):
            outcome = (candidate.gate_failure if candidate.ev is None else "ACCEPTED" if candidate is winner
                       else "LOST" if decision.admissible else "REJECTED")
            history.append_candidate(t, candidate.variant, candidate.edits, outcome, decision.delta_S,
                decision.delta_C, candidate is winner, decision.S, decision.C,
                digest(record.get("diff", "")), decision.reason)
            record.update(outcome=outcome, decision=decision.to_json())
            save_record(directory / f"candidate-{candidate.variant}.json", record)
        final_measurement = selected["measurement"] if selected else incumbent
        final_score = final_measurement["evaluation"]["S"]
        state.update(generation=t + 1, incumbent=final_measurement,
            active_id=selected["child_id"] if selected else state["active_id"],
            active_source_sha256=final_measurement["source_sha256"],
            historical_best=max(state["historical_best"], final_score),
            trajectory=state["trajectory"] + [final_score], history=history.rows,
            analysis=analysis["report"])
        source = selected["source"] if selected else parent_source
        candidate_snapshot = replace(base, version=replace_component(base.version, "policy", {"source": source}),
                                     state_json=json_text(state))
        check(candidate_snapshot)
        evidence = {"optimizer": "rrsi", "upstream_revision": REVISION, "epoch": t,
            "proposed_source": source, "parent_id": check(base)["active_id"],
            "child_id": selected["child_id"] if selected else None, "selected_id": state["active_id"],
            "inspiration_ids": [], "native_admitted": winner is not None,
            "platform_accepted": True, "extra_gate": "rrsi_native_round_state_then_independent_review",
            "native_acceptance_rule": "noise_floor_then_cost_then_highest_score",
            "candidates": records, "calibration": state["calibration"],
            "role_calls": provider.calls, "context_sha256": digest(context),
            "history_only": winner is None, "score_gain": final_score - inc.S}
        draft = CandidateDraft(base.sha256, candidate_snapshot, True, json_text(evidence), self.provider.origin)
        save_record(directory / "draft.json", draft)
        return draft

    def activate(self, command):
        if type(command) is not ActivationCommand:
            raise ValidationError("Expected a platform activation command")
        existing = self.activation_status(command.operation_id)
        if existing is not None:
            return super().activate(command)
        base = self.snapshot()
        before, after = check(base), check(command.candidate)
        validate_update(base.version.component("policy")["source"], command.candidate.version.component("policy")["source"])
        if (command.candidate.version.component("task_contract") != base.version.component("task_contract")
                or before["config"] != after["config"] or before["seed"] != after["seed"]
                or after["generation"] != before["generation"] + 1):
            raise IntegrityError("RRSI activation changed its frozen contract or round")
        for path in (self.directory / "proposals").glob("*/draft.json"):
            draft = CandidateDraft.from_dict(read_record(path))
            if (draft.base_sha256 == command.identity.base_sha256 and draft.candidate == command.candidate
                    and draft.native_valid and decode_json(draft.native_evidence_json)["platform_accepted"]):
                return super().activate(command)
        raise IntegrityError("RRSI activation lacks a matching completed proposal")
