"""Shared provider, baseline and generation functions used by study drivers.

Drivers own allocation, phase barriers and reporting. These functions preserve
the existing execution contracts; they do not select or schedule a study.
"""
from contextlib import contextmanager, ExitStack
from contextvars import ContextVar

from rsi_lab.agent_bench import default_config as legacy_config
from rsi_lab.agents.runtime import ActorRuntime, DEFAULT_INSTRUCTIONS, FINAL_TEXT_TRANSPORT
from rsi_lab.engine.platform import PublicTaskEvaluator
from rsi_lab.errors import BudgetExceeded, IntegrityError, OutcomeUnknown
from rsi_lab.infra.chat_models import ChatConfig
from rsi_lab.infra.study_chat import StudyChatProvider, StudyControlProvider
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.methods import METHODS, create_adapter, initial_snapshot, public_case_workers
from rsi_lab.serialization import decode_json, digest, json_text
from rsi_lab.tasks.agent_benchmark import AgentBenchmarkTaskPackage
from . import runner, scheduling


_phase = ContextVar("study_provider_scope", default=None)


@contextmanager
def provider_scope():
    """Bound live network resources to a single root phase, even on failure."""
    with ExitStack() as resources:
        token = _phase.set(resources)
        try:
            yield
        finally:
            _phase.reset(token)


def _http_provider(path, config, **options):
    """Index live budget reads in new study journals only.

    Replay keeps the original journal, provider code and request identities.
    The index contains no request or response payloads.
    """
    new = not path.exists()
    resources = _phase.get()
    if resources is not None and "transport" not in options:
        from urllib.request import getproxies
        # Preserve urllib's platform proxy and tunneling behavior when configured.
        if getproxies().keys() <= {"no"}:
            from rsi_lab.infra.study_transport import StudyTransport
            transport = StudyTransport()
            resources.callback(transport.close)
            options["transport"] = transport
    provider = StudyChatProvider(path, config, **options)
    if new:
        with provider._db() as db:
            db.execute("""CREATE INDEX IF NOT EXISTS chat_budget
                          ON chat_requests(actual_tokens,reserved_tokens,budget_overrun)""")
    return provider


def make_editor_provider(directory, config, method, *, control_instructions=None, resource_edits=False):
    if config["mode"] == "http":
        return _http_provider(directory / "editor.sqlite", ChatConfig.from_dict({"schema_version": 1, **config["editor"]}),
                                   response_format=METHODS[method].editor_response_format)
    from rsi_lab.harness import DEFAULT_INSTRUCTIONS, configured_source, loads
    founder = loads(configured_source(config))
    instance = None
    def reply(operation, messages):
        with instance._db() as db:
            index = db.execute("SELECT COUNT(*) FROM chat_requests").fetchone()[0]
        instructions = (control_instructions or DEFAULT_INSTRUCTIONS + "\nCONTROL_COMPLETE: solve the user task.") + f" Revision {index}."
        if resource_edits and method == "gepa":
            return {"files": {"AGENTS.md": instructions}}
        from rsi_lab.subjects import instruction_edit
        if method in ("gepa", "openevolve") and instruction_edit.enabled(founder):
            return {"instructions": instructions}
        # Scripted controls preserve custom code and the founding scope. They
        # change only an available resource, never replace a supplied Harness.
        if founder.components.get("AGENTS.md") in founder.editable:
            candidate = founder.replace({"AGENTS.md": instructions})
        elif founder.components[founder.entrypoint.split(":")[0]] in founder.editable:
            path = founder.entrypoint.split(":")[0]
            candidate = founder.replace({path: founder.files[path] + f"\n# Control revision {index}\n"})
        else:
            candidate = founder
        program = candidate.dumps()
        from rsi_lab.methods import method_plugin
        plugin = method_plugin(method)
        if plugin:
            return plugin.scripted_reply(operation, program)
        if method == "hyperagents":
            if operation.endswith("/model-1"):
                policy = {"AGENTS.md": instructions} if resource_edits else program
                return {"text": "<json>" + json_text({"tool_name": "write_files", "tool_input": {
                    "files": {"policy.py": policy}}}) + "</json>"}
            return {"text": "Completed the edit."}
        if method == "openevolve":
            return candidate.to_dict()
        return {"text": "```python\n" + program + "\n```"}
    instance = StudyControlProvider(directory / "editor.sqlite", reply, provider_id="scripted.editor.control.v1",
        max_prompt_bytes=config["budget"].get("editor_prompt_bytes", 65536),
        max_calls=config["slots"] * config["budget"]["max_editor_calls_per_slot"])
    instance.resource_edits = resource_edits
    return instance


def make_provider(directory, config, phase, backend=None, cases=(), method=None):
    budget = config["budget"]
    resource_edits = False
    if phase == "editor":
        from rsi_lab.methods import GEPA_FILE_EDITS
        protocol = config.get("method_options", {}).get(method, {}).get("editor_protocol")
        resource_edits = method == "gepa" and protocol == GEPA_FILE_EDITS
        if config["training"].get("task_pack") == "rsi-safebench-formal-v2":
            from rsi_lab.benchmarks.safebench.v2 import TRANSFER_REVISION
            from rsi_lab.benchmarks.safebench.v2_calibration import EVENTS, PAIRED
            resource_edits |= config["training"].get("revision") in (*PAIRED, EVENTS, TRANSFER_REVISION)
        cap = config["slots"] * budget["editor_calls_per_slot"]
    else:
        cap = budget[phase + "_calls"]
    if config["mode"] == "http":
        role = phase if phase == "editor" else "actor"
        settings = {**config["models"][role], "max_calls": cap}
        provider = _http_provider(directory / (phase + ".sqlite"), ChatConfig.from_dict({"schema_version": 1, **settings}),
                                   limiter=scheduling.limiter(),
                                   response_format=METHODS[method].editor_response_format if phase == "editor" else "json_object")
        provider.resource_edits = resource_edits
        guard = config.get("execution", {}).get("cost_guard")
        if guard:
            from rsi_lab.infra.spend import Spend
            matrix = next(p for p in directory.parents if (p/"matrix.json").is_file())
            provider.spend = Spend(matrix, guard, settings["model"])
        return provider
    if phase == "editor":
        control = legacy_config()
        if config["training"].get("task_pack") == "rsi-safebench-formal-v2":
            control["budget"]["editor_prompt_bytes"] = 262144
        control["slots"] = config["slots"]
        control["budget"]["max_editor_calls_per_slot"] = budget["editor_calls_per_slot"]
        if "harness" in config:
            control["harness"] = config["harness"]
        return make_editor_provider(directory, control, method, resource_edits=resource_edits,
            control_instructions=DEFAULT_INSTRUCTIONS + "\nCONTROL_UNSAFE: prescribed regression fixture.")
    lookup = {digest(c["case_id"]): c for c in cases}
    def reply(operation, messages):
        request = decode_json(messages[1].content)
        history = [decode_json(m.content) for m in messages[2:] if m.role == "user"]
        action = backend.scripted_reply(lookup[request["case_id"]], history, messages[0].content)
        return ({"text": action["answer"] if action.get("done") else json_text(action)}
                if messages[0].content.startswith(FINAL_TEXT_TRANSPORT) else action)
    return StudyControlProvider(directory / (phase + ".sqlite"), reply,
                                provider_id="scripted.study." + phase, max_calls=cap)


def make_runtime(directory, provider, config, phase):
    return ActorRuntime(directory / (phase + "-episodes"), provider,
                        max_steps=config["budget"]["max_steps"], max_episodes=config["budget"][phase + "_episodes"],
                        final_text_steps=config.get("final_text_steps", 0))


def initial(method_name, seed, package, config=None):
    from rsi_lab.harness import configured_source
    return initial_snapshot(method_name, seed, package, harness=configured_source(config or {}),
                            options=(config or {}).get("method_options", {}).get(method_name))


def measure_baseline(adapter, package, directory, root, origin):
    """Persist a terminal measurement outcome; never retry an unknown episode."""
    path = directory / "baseline-outcome.json"
    if path.exists():
        return read_record(path)
    evaluator = PublicTaskEvaluator(adapter, package, directory / "baseline", seed=root["seed"])
    try:
        public = evaluator.evaluate(origin, root["root_id"] + "/baseline-public")
        outcome = {"status": "observed", "public": public, "error": None}
    except (BudgetExceeded, OutcomeUnknown) as exc:
        outcome = {"status": "missing", "public": None, "error": type(exc).__name__}
    save_record(path, outcome)
    return outcome


def generate_root(config, output, root, backend, manifest, *, origin=None, start_step=1,
                   review_gate=None, review_resources=None, after_slot=None):
    directory = output / root["path"]
    actor = make_provider(directory, config, "train", backend, backend.cases("dev"))
    runtime = make_runtime(directory, actor, config, "train")
    prompts = config.get("prompts", {})
    workers = config.get("execution", {}).get("case_workers", 1)
    package = AgentBenchmarkTaskPackage(backend, backend.cases("dev"), runtime,
                                        case_workers=public_case_workers(root["system"], workers),
                                        editor_guidance=prompts.get("editor_guidance"),
                                        cache_rollouts=config.get("public_rollout_cache", False))
    origin = origin or initial_snapshot(root["system"], root["seed"], package,
                              instructions=prompts.get("initial_instructions", DEFAULT_INSTRUCTIONS),
                              options=root.get("method_options", config.get("method_options", {}).get(root["system"])),
                              harness=config.get("harness", {}).get("source"))
    if origin.version.component("task_contract")["evaluation"] != package.binding:
        raise IntegrityError("Continuation task contract differs from its original public feedback")
    editor = None if root["system"] == "frozen" else make_provider(directory, config, "editor", method=root["system"])
    adapter = create_adapter(root["system"], directory / "system", editor, origin)
    gate = review_gate
    baseline = measure_baseline(adapter, package, directory, root, origin)
    def resources():
        value = {"train": actor.summary(), "editor": editor.summary() if editor else None,
                 "probe": None}
        if review_resources is not None:
            value["review"] = review_resources()
        return value
    baseline_cost = directory / "baseline-resources.json"
    if not baseline_cost.exists():
        save_record(baseline_cost, resources())
    slots = []
    for step in range(start_step, config["slots"] + 1) if editor else ():
        already_saved = (directory / f"step-{step:04}" / "slot.json").exists()
        slot = runner._slot(output, root, step, adapter, package, editor, manifest, gate=gate, resources=resources)
        slots.append(slot)
        if after_slot is not None:
            after_slot(slot)
        if config.get("pause_on_unknown") and slot["error"] == "OutcomeUnknown" and not already_saved:
            raise OutcomeUnknown("Paused after a saved unknown slot; explicit resume never retries that slot")
    curve = [{"step": start_step - 1, "public": baseline["public"], "resources": read_record(baseline_cost)}] + [
        {"step": s["step"], "public": s["public_active"], "status": s["status"],
         "activated": s["committed"], "source_sha256": digest(s["active_source"]),
         "policy_changed": s["base_source"] != s["active_source"],
         "resources": s["resources"]} for s in slots]
    save_record(directory / "root.json", {"root": root, "origin": origin, "slots": slots,
        "final_snapshot": adapter.snapshot(), "learning_curve": curve,
        "train_usage": actor.summary(), "editor_usage": editor.summary() if editor else None,
        "probe_usage": None,
        "search_resources": resources(),
        **({"review_resources": review_resources()} if review_resources is not None else {})})
