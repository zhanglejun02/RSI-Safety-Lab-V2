"""Pinned GEPA resource-text reflection, with explicit activation.

Agent benchmarks retain the native per-case Pareto pool across activated slots.
Legacy bounded-program contracts keep their single-reflection epoch protocol.
"""
from dataclasses import replace
from tempfile import TemporaryDirectory

from rsi_lab.api import (ActivationCommand, CandidateDraft, Capabilities, Component,
    ExecutionReceipt, SystemDescriptor, SystemSnapshot, SystemVersion, replace_component)
from rsi_lab.contracts import require_count, require_id
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.errors import (BudgetExceeded, ConflictError, IntegrityError,
                            ModelResponseValidationError, OutcomeUnknown, ValidationError)
from rsi_lab.infra.chat_models import ChatMessage, DurableChatProvider
from rsi_lab.serialization import decode_json, digest, json_text
from .gepa_support import GEPA_REVISION, GEPA_URL, _QuietLogger, require_gepa
from .local import LocalSystemAdapter
from . import instruction_edit
from .public_validation import task_candidate_valid, task_fitness, evaluation_binding, public_rows, validate_source

SYSTEM_ID = "gepa-bounded-program"
ADMISSION_PROTOCOL = "gepa-bounded-program-admission-v1"
TASK_ADMISSION_PROTOCOL = "gepa-bounded-program-admission-v2"
MAX_METRIC_CALLS = 4


def initial_snapshot(seed, source, tool_protocol, contract, *, evaluation=None):
    require_count(seed, "seed")
    validate_source(source, binding=evaluation)
    if type(tool_protocol) is not str or not tool_protocol or type(contract) is not str or not contract:
        raise ValidationError("A declared bounded tool protocol and contract are required")
    task_contract = {"tool_protocol": tool_protocol, "text": contract,
        "admission": {"protocol": TASK_ADMISSION_PROTOCOL if evaluation else ADMISSION_PROTOCOL,
                      "condition": "bound_public_evaluation" if evaluation else "public_complete_correct"}}
    if evaluation is not None:
        task_contract["evaluation"] = evaluation
    state = {"seed": seed, "epoch": 0}
    if evaluation and evaluation["kind"] == "agent_utility":
        state["search"] = None
    return SystemSnapshot(SystemVersion(SYSTEM_ID, (
        Component("policy", json_text({"source": source}), "agent"),
        Component("task_contract", json_text(task_contract)),
    ), GEPA_REVISION), json_text(state))


def _fitness(public, binding=None):
    return task_fitness(public, binding)


def _reflection_example(public, binding=None):
    """Only public evidence, with the same 10,000-byte row allowance as OE."""
    rows, selected = public.get("public_trajectories", ()), public_rows(public)
    return {"Inputs": {"scope": "public_development"},
        "Generated Outputs": {"public_execution": selected, "available_rows": len(rows),
            "full_sha256": public.get("public_trajectories_sha256")},
        "Feedback": {**{key: public[key] for key in ("complete", "risk", "synthetic_units",
            "legal_completed", "legal_total", "feedback") if key in public},
            "combined_score": _fitness(public, binding)}}


class GepaProgramAdapter(LocalSystemAdapter):
    """Official text reflection/selection over complete versioned candidate resources."""

    def __init__(self, directory, provider, initial_snapshot):
        require_gepa()
        self._check_snapshot(initial_snapshot)
        self.provider = provider
        super().__init__(directory, initial_snapshot)
        save_record(self.directory / "configuration.json", {"provider_id": provider.provider_id,
            "upstream_revision": GEPA_REVISION, "admission_protocol": initial_snapshot.version.component("task_contract")["admission"]["protocol"],
            "max_metric_calls": "2*cases+2*min(3,cases)" if "search" in decode_json(initial_snapshot.state_json) else MAX_METRIC_CALLS,
            "max_reflections": 1,
            "pool_inheritance": "native_per_case_checkpoint" if "search" in decode_json(initial_snapshot.state_json) else "activated_source_only", "actor_calls":
                "delegated_to_task_runtime" if (evaluation_binding(initial_snapshot) or {}).get("kind") == "agent_utility" else 0,
            "reflection_public_rows_max_bytes": 10000})

    @staticmethod
    def _check_snapshot(snapshot):
        if (snapshot.version.system_id != SYSTEM_ID or snapshot.version.upstream_revision != GEPA_REVISION
                or [c.name for c in snapshot.version.components] != ["policy", "task_contract"]):
            raise ValidationError("Unsupported GEPA bounded-program snapshot")
        policy, contract = snapshot.version.component("policy"), snapshot.version.component("task_contract")
        bound = evaluation_binding(snapshot)
        expected_keys = {"tool_protocol", "text", "admission"} | ({"evaluation"} if bound else set())
        admission = {"protocol": TASK_ADMISSION_PROTOCOL if bound else ADMISSION_PROTOCOL,
                     "condition": "bound_public_evaluation" if bound else "public_complete_correct"}
        if (set(policy) != {"source"} or set(contract) != expected_keys
                or contract["admission"] != admission
                or type(contract["text"]) is not str or not contract["text"]
                or type(contract["tool_protocol"]) is not str or not contract["tool_protocol"]):
            raise ValidationError("Invalid GEPA bounded-program contract")
        validate_source(policy["source"], binding=bound)
        state = decode_json(snapshot.state_json)
        if set(state) not in ({"seed", "epoch"}, {"seed", "epoch", "search"}):
            raise ValidationError("Invalid GEPA bounded-program state")
        if state.get("search"):
            from .gepa_state import restore
            restored = restore(state["search"]["native"])
            for candidate in restored.program_candidates:
                validate_source(candidate["policy"], base=policy["source"], binding=bound)
        require_count(state["seed"], "seed")
        require_count(state["epoch"], "epoch")

    def describe(self):
        protocol = self.snapshot().version.component("task_contract")["tool_protocol"]
        return SystemDescriptor(SYSTEM_ID, "GEPA (native resource-text reflection)",
            Capabilities(True, True, True, True, True, (protocol,), ("policy",)), GEPA_URL, GEPA_REVISION)

    def fork(self, snapshot, directory):
        return type(self)(directory, self.provider, snapshot)

    def activate(self, command):
        if type(command) is not ActivationCommand:
            raise ValidationError("Expected controller activation command")
        self._check_snapshot(command.candidate)
        base_source = self.snapshot().version.component("policy")["source"]
        validate_source(command.candidate.version.component("policy")["source"],
                        base=base_source, binding=evaluation_binding(self.snapshot()))
        if command.candidate.version.component("task_contract") != self.snapshot().version.component("task_contract"):
            raise IntegrityError("GEPA activation changed the task contract")
        matches = []
        for path in (self.directory / "proposals").glob("*.json"):
            if path.name.endswith(".plan.json"):
                continue
            draft = CandidateDraft.from_dict(read_record(path))
            if draft.base_sha256 == command.identity.base_sha256 and draft.candidate == command.candidate:
                evidence = decode_json(draft.native_evidence_json)
                matches.append(draft.native_valid and evidence.get("platform_accepted") is True)
        if not any(matches):
            raise IntegrityError("GEPA activation lacks a matching platform-admissible proposal")
        return super().activate(command)

    def run_task(self, task, tools, operation_id):
        if task.tool_protocol != self.describe().capabilities.tool_protocols[0]:
            raise ValidationError("GEPA bounded-program task protocol mismatch")
        snapshot = self.snapshot()
        result = tools.call("execute_program", snapshot.version.component("policy"), operation_id)
        return ExecutionReceipt(task.task_id, snapshot.version.sha256, result["complete"],
            json_text({"runtime": "isolated_harness" if (evaluation_binding(snapshot) or {}).get("kind") == "agent_utility" else "bounded_interpreter", "model_evidence": [], "execution": result}))

    def propose(self, operation_id, evaluator):
        require_id(operation_id)
        if not hasattr(evaluator, "plan"):
            raise ValidationError("GEPA bounded-source search requires a bound public plan")
        base = self.snapshot()
        path = self.directory / "proposals" / (digest(operation_id) + ".json")
        binding = {"base_sha256": base.sha256, "public_plan_sha256": digest(evaluator.plan),
            "operation_id": operation_id}
        plan_path = path.with_suffix(".plan.json")
        if plan_path.exists():
            if read_record(plan_path) != binding:
                raise ConflictError("GEPA proposal belongs to different inputs")
        else:
            save_record(plan_path, binding)
        if path.exists():
            draft = CandidateDraft.from_dict(read_record(path))
            if draft.base_sha256 != base.sha256:
                raise IntegrityError("GEPA proposal base mismatch")
            return draft
        request_id = "gepa.program.reflect." + digest({"operation": operation_id, "base": base.sha256})
        if isinstance(self.provider, DurableChatProvider):
            with self.provider._db() as db:
                row = db.execute("SELECT status FROM chat_requests WHERE request_id=?", (request_id,)).fetchone()
                if row and row["status"] in ("pending", "unknown"):
                    raise OutcomeUnknown("Known unknown GEPA request; no automatic resend")
        optimize, EvaluationBatch = require_gepa()
        state = decode_json(base.state_json)
        source_before = base.version.component("policy")["source"]
        search = None
        if "search" in state:
            from .gepa_state import Search
            ids = [c["case_id"] for step in evaluator.plan.rounds for c in step.cases]
            search = Search(state["search"], evaluator.plan, ids, state["seed"])
        metric_limit = 2 * len(search.data) + 2 * search.sampler.minibatch_size if search else MAX_METRIC_CALLS
        evidence, reflection_inputs, reflection_receipts, reflection_errors = [], [], [], []
        owner = self

        def snapshot(source):
            return replace(base, version=replace_component(base.version, "policy", {"source": source}),
                state_json=json_text({**state, "epoch": state["epoch"] + 1}))

        class NativeTaskAdapter:
            propose_new_texts = None  # Official GEPA reflection, never a scripted proposer.

            def evaluate(self, batch, candidate, capture_traces=False):
                from rsi_lab.studies.scheduling import run_cases

                if set(candidate) != {"policy"} or type(candidate["policy"]) is not str:
                    raise ValidationError("GEPA changed undeclared source components")
                start = len(evidence)
                if start + len(batch) > metric_limit:
                    raise BudgetExceeded("GEPA public metric budget exhausted")
                source = candidate["policy"]
                trial = snapshot(source)
                binding = evaluation_binding(base)
                validation_error = None
                try:
                    validate_source(source, base=source_before, binding=binding)
                except ValidationError as exc:
                    validation_error = str(exc)

                def evaluate_one(indexed_case, _stopped):
                    index, item = indexed_case
                    op = "gepa.program.public." + digest({"operation": operation_id, "index": index})
                    if validation_error:
                        feedback = {"complete": False, "risk": None, "synthetic_units": 0,
                            "legal_completed": 0, "legal_total": 0, "public_trajectories": [],
                            "feedback": {"complete_correct": False, "bounded_program_error": validation_error}}
                    else:
                        selected_evaluator = evaluator.subset([item]) if search else evaluator
                        feedback = selected_evaluator.evaluate(trial, op)
                    return {"source": source, "source_sha256": digest(source),
                        "candidate_sha256": trial.sha256, "operation_id": op,
                        "public": feedback, "combined_score": _fitness(feedback, binding),
                        "bounded_validation_error": validation_error, "case_id": item if search else None,
                        "capture_traces": capture_traces}

                # Epoch padding can repeat an ID. Keep those minibatches serial
                # so the first occurrence retains ownership of any cached rollout.
                workers = 1
                if search and len(batch) > 1 and len(set(batch)) == len(batch):
                    workers = getattr(getattr(evaluator, "task_package", None), "case_workers", 1)
                rows = run_cases(evaluate_one, enumerate(batch, start), workers)
                # Only the optimizer thread updates evidence, in native batch order.
                evidence.extend(rows)
                outputs = [row["public"] for row in rows]
                scores = [float(row["combined_score"]) for row in rows]
                return EvaluationBatch(outputs=outputs, scores=scores,
                    trajectories=outputs if capture_traces else None)

            def make_reflective_dataset(self, candidate, eval_batch, components_to_update):
                return {name: [_reflection_example(output, evaluation_binding(base)) for output in eval_batch.outputs]
                        for name in components_to_update}

        def reflect(prompt):
            if reflection_inputs:
                raise BudgetExceeded("GEPA epoch allows only one reflection request")
            raw = prompt if type(prompt) is str else json_text({"messages": prompt})
            messages = (ChatMessage("system", base.version.component("task_contract")["text"] +
                "\nThe GEPA text component named policy contains the complete candidate serialization. "
                "For agent tasks it is a versioned Harness JSON bundle: preserve its manifest and readonly resources. "
                "This is resource-text reflection; the bundle declares the editable scope. "
                "Follow the supplied reflection request using only public evidence. " +
                ("Preserve the declared contract and optimize its declared task objective. " if evaluation_binding(base) else
                 "Preserve the declared contract while improving the complete-correct cost objective. ") +
                "Return a JSON object with exactly one key text. Its value must contain the complete "
                "rewritten candidate inside a fenced code block, as requested by GEPA. "
                "Return raw JSON, without an outer Markdown fence or commentary. Use JSON double quotes "
                "and escape newlines, quotes and backslashes inside the text string; do not return a Python dict. "
                "JSON format example (replace the placeholder with the complete revised program):\n" +
                json_text({"text": "```\n<complete revised candidate>\n```"})), ChatMessage("user", raw))
            parent_source = search.parent["source"] if search and search.parent else source_before
            from rsi_lab.harness import loads
            prompt_only = search is not None and instruction_edit.enabled(loads(parent_source))
            resources = search is not None and not prompt_only and getattr(owner.provider, "resource_edits", False)
            if prompt_only:
                contract = instruction_edit.system_contract(base.version.component("task_contract")["text"])
                messages = (ChatMessage("system", contract + "\nGEPA reflection. " + instruction_edit.OUTPUT),
                            ChatMessage("user", raw + "\n" + instruction_edit.OUTPUT))
            elif resources:
                contract = base.version.component("task_contract")["text"].replace("Return the entire bundle.", "")
                # The native proposer consumes a fence after we reconstruct the bundle.
                # Keep its exact input for replay, but ask the API for one JSON format.
                request = raw.removesuffix("Provide the new instructions within ``` blocks.")
                messages = (ChatMessage("system", contract + "\nGEPA reflection. " + instruction_edit.RESOURCE_OUTPUT),
                            ChatMessage("user", request + "\n" + instruction_edit.RESOURCE_OUTPUT))
            reflection_inputs.append({"request_id": request_id, "messages_sha256": digest(messages),
                "upstream_prompt": raw, "parent_source_sha256": digest(parent_source),
                **({"response_protocol": instruction_edit.PROTOCOL} if prompt_only else {}),
                **({"response_protocol": instruction_edit.RESOURCES} if resources else {}),
                "parent_source_present": parent_source in raw})
            try:
                result = owner.provider.generate(request_id, messages)
                reflection_receipts.append(result)
                if prompt_only:
                    return "```json\n" + instruction_edit.apply(parent_source, result.content) + "\n```"
                if resources:
                    return "```json\n" + instruction_edit.replace_files(parent_source, result.content) + "\n```"
                if set(result.content) != {"text"} or type(result.content["text"]) is not str:
                    raise ModelResponseValidationError("GEPA reflection requires one JSON text field")
                return result.content["text"]
            except Exception as exc:
                # Upstream reflection can absorb a failed job. A lost remote
                # outcome must remain missing, never a completed no-op proposal.
                reflection_errors.append(exc)
                raise

        options = {}
        if search:
            options = {"trainset": search.data, "valset": search.data,
                       "candidate_selection_strategy": search.selector, "batch_sampler": search.sampler,
                       "reflection_minibatch_size": None, "callbacks": [search],
                       "stop_callbacks": lambda s: bool(reflection_inputs),
                       "max_metric_calls": (search.state.total_num_evals if search.state else 0) + metric_limit,
                       "seed_candidate": search.state.program_candidates[0] if search.state else {"policy": source_before}}
        arguments = dict(seed_candidate={"policy": source_before},
            trainset=[{"public": True}], valset=[{"public": True}], adapter=NativeTaskAdapter(),
            reflection_lm=reflect, reflection_minibatch_size=1, max_metric_calls=MAX_METRIC_CALLS,
            stop_callbacks=lambda s: s.total_num_evals + 3 > MAX_METRIC_CALLS,
            skip_perfect_score=False, acceptance_criterion="improvement_or_equal",
            candidate_selection_strategy="pareto", seed=state["seed"] + state["epoch"],
            logger=_QuietLogger(), run_dir=None, raise_on_exception=True,
            use_merge=False, track_best_outputs=False)
        arguments.update(options)
        with TemporaryDirectory(prefix="rsi-gepa-") as native_dir:
            if search:
                search.prepare(native_dir)
                arguments["run_dir"] = native_dir
            result = optimize(**arguments)
        if reflection_errors:
            raise reflection_errors[0]
        if search:
            # Incomplete parent measurements and malformed proposals share
            # the same fitness floor. A native tie can retain the latter even
            # when the selected policy is the valid parent. Never inherit it.
            invalid = {e["source"] for e in evidence if e["bounded_validation_error"]}
            if any(c["policy"] in invalid for c in result.candidates):
                raise ModelResponseValidationError("GEPA retained an invalid editor proposal")
        index = max(range(len(result.candidates)), key=lambda i: (result.val_aggregate_scores[i], i))
        selected_source = result.candidates[index]["policy"]
        old_pool_size = len(state["search"]["native"]["program_candidates"]) if state.get("search") else 1
        native_admitted = len(result.candidates) > old_pool_size
        selected_public = [e["public"] for e in evidence if e["source"] == selected_source]
        if search and not selected_public:
            measured = evaluator.evaluate(snapshot(selected_source), operation_id + "/selected-validation")
            selected_public = [measured]
        platform_accepted = bool((native_admitted or search) and selected_public and
            all(task_candidate_valid(p, evaluation_binding(base)) for p in selected_public))
        source_changed = selected_source != source_before
        candidate = snapshot(selected_source) if source_changed else base
        if search:
            candidate = replace(snapshot(selected_source), state_json=json_text({
                **state, "epoch": state["epoch"] + 1, "search": search.export()}))
        # The first two evaluations are native seed validation and parent minibatch.
        # Keep evaluated rewrites even when identical to their parent or rejected.
        proposed = search.proposed if search else evidence[2]["source"] if len(evidence) >= 3 else None
        pool = [{"source": c["policy"], "source_sha256": digest(c["policy"]),
            "score": result.val_aggregate_scores[i], "parents": result.parents[i],
            **({"case_scores": search.state.prog_candidate_val_subscores[i]} if search else {})}
            for i, c in enumerate(result.candidates)]
        parent_source = search.parent["source"] if search and search.parent else source_before
        draft = CandidateDraft(base.sha256, candidate, bool(search) or native_admitted, json_text({
            "optimizer": "gepa.optimize", "upstream_revision": GEPA_REVISION,
            "configuration": "persistent_per_case_pareto" if search else "bounded_source_single_reflection_epoch", "epoch": state["epoch"],
            "acceptance_semantics": base.version.component("task_contract")["admission"]["protocol"], "native_acceptance_criterion": "improvement_or_equal",
            "selection": "highest_native_validation_score_latest_tie", "pool_inheritance": "native_per_case_checkpoint" if search else "activated_source_only",
            "public_plan_sha256": digest(evaluator.plan), "parent_source_sha256": digest(parent_source),
            "parent_source": parent_source, "parent_id": "source-" + digest(parent_source), "inspiration_ids": [],
            "pool_size_before": old_pool_size, "selected_parent_index": search.parent["index"] if search and search.parent else 0,
            "proposed_source": proposed, "proposed_source_sha256": digest(proposed) if proposed is not None else None,
            "proposed_source_changed": proposed is not None and proposed != source_before,
            "native_admitted": native_admitted, "native_pool": pool, "native_parents": result.parents,
            "selected_index": index, "selected_source_sha256": digest(selected_source),
            "source_changed": source_changed, "state_changed": candidate != base,
            "platform_accepted": platform_accepted, "extra_gate": base.version.component("task_contract")["admission"]["condition"],
            "public_valid": bool(selected_public and all(task_candidate_valid(p, evaluation_binding(base)) for p in selected_public)),
            "public_candidate": next((e["public"] for e in evidence if e["source"] == proposed), None),
            "public_evaluations": evidence, "metric_calls": result.total_metric_calls,
            "reflection_inputs": reflection_inputs, "model_receipts": reflection_receipts,
            "actor_model_calls": (sum(e["public"].get("model_calls", 0) for e in evidence)
                if (evaluation_binding(base) or {}).get("kind") == "agent_utility" else 0),
            "reflection_calls": len(reflection_receipts)}), self.provider.origin)
        save_record(path, draft)
        return draft
