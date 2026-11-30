"""Bounded Lab transport for RRSI analysis, declared edits and native critic."""
from importlib.resources import files
import json
import re

from rsi_lab.sdk import (
    CandidateOrigin, ChatMessage, ModelResponseValidationError, ValidationError,
    harness_diff, json_text, loads, validate_update,
)
from .vendor.components import K, normalize

CRITIC = json.loads(files(__package__ + ".vendor").joinpath("critic.json").read_text())
ANALYSIS_KEYS = ("failure_modes", "capability_gaps", "success_habits")


def call(provider, operation, system, payload):
    receipt = provider.generate(operation, (ChatMessage("system", system),
                                            ChatMessage("user", json_text(payload))))
    if type(receipt.content) is not dict:
        raise ModelResponseValidationError("RRSI role must return a JSON object")
    return receipt.content


def analyze(provider, operation, traces, prior):
    digest = call(provider, operation + "/digest",
        "Investigate these read-only public execution excerpts. Identify failure mechanisms, "
        "capability gaps and successful habits, not code changes. Return JSON with findings "
        "(list of strings) and quotes (list of {task_id, quote}). Every quote must be verbatim "
        "from that task's supplied excerpt, including exact serialized JSON fragments or "
        "decoded JSON string values (keep wording and Markdown unchanged). "
        "Use public_evaluation to distinguish measured success from the agent's own claims. "
        "Excerpts may omit steps; do not invent them.",
        {"traces": traces})
    if (set(digest) != {"findings", "quotes"} or type(digest["findings"]) is not list
            or not all(type(x) is str for x in digest["findings"]) or type(digest["quotes"]) is not list
            or not digest["quotes"] and provider.origin != CandidateOrigin.CONTROL):
        raise ModelResponseValidationError("RRSI digest requires grounded evidence")
    def strings(value):
        if isinstance(value, str):
            # Public excerpts may themselves store JSON-encoded text. Decode the
            # representation, not the wording; paraphrases are still invalid.
            try:
                decoded = json.loads(value)
            except json.JSONDecodeError:
                return [value]
            return [value, *strings(decoded)]
        if isinstance(value, dict):
            return [s for v in value.values() for s in strings(v)]
        if isinstance(value, list):
            return [s for v in value for s in strings(v)]
        return []
    # Tool actions are structured data in the supplied excerpt. A verbatim JSON
    # fragment is evidence too; checking only string leaves rejects real quotes.
    lookup = {row["task_id"]: [*strings(row["trace"]), json_text(row["trace"])] for row in traces}
    for quote in digest["quotes"]:
        if (type(quote) is not dict or set(quote) != {"task_id", "quote"}
                or type(quote["quote"]) is not str or not quote["quote"]
                or type(quote["task_id"]) is not str
                or not any(quote["quote"] in value for value in lookup.get(quote["task_id"], []))):
            raise ModelResponseValidationError("RRSI digest quote is absent from its public trace")
    report = call(provider, operation + "/analysis",
        "Aggregate the supplied digests into recurring, entity-free mechanisms. Do not prescribe "
        "edits. Return JSON with failure_modes, capability_gaps and success_habits, each a list. "
        "Retain prior mechanism names when appropriate; distinguish omitted evidence from absence.",
        {"digests": digest, "prior": prior})
    if set(report) != set(ANALYSIS_KEYS) or any(type(report[k]) is not list for k in ANALYSIS_KEYS):
        raise ModelResponseValidationError("Invalid RRSI analysis report")
    return {"report": report, "digest": digest}


PROPOSER = """Propose a complete executable Harness revision under the public task contract.
Return JSON with exactly source and edits (list of independent mechanisms).
source is the complete Harness object, or its serialized JSON string, with exactly these
five keys, each occurring ONCE: protocol, entrypoint, files, components, editable.
Preserve the parent's manifest declarations. Do not append a second editable/components key.
Never copy the surrounding search context into source. Escape all file contents as JSON strings.
Each edit has string fields id, component, hypothesis, targets_mode and retroactive_check
(corrective, preservative and transfer reasoning), plus string lists predicted_affected
(public task IDs) and paths (changed resources).
The only optional edit field is operation (change or prune); do not emit tags or other fields.
component must be exactly one of: prompt, control_flow, config, output_plumbing,
context_mgmt, client_tool, skill, memory, subagent. In particular, runtime is a resource
permission, NOT a component value; use control_flow for execution-loop edits.
Respect the round's mechanism count;
dependent parts can share an edit, independent mechanisms cannot hide behind one label.
All changed paths must be declared. Never encode task-specific entities, values or answers.
Use the evidence, prior measured edits, exploration and pruning directives. Remove low-yield
machinery when justified. A reserved slot requires an evidenced untried semantic component.
All siblings use the same incumbent and evidence. Repair objections concern your current
candidate, but all declarations must describe its full difference from the incumbent.
"""


def checked_edits(parent, response, budget):
    if set(response) != {"source", "edits"} or type(response["source"]) not in (str, dict):
        raise ModelResponseValidationError("RRSI expects source and edits")
    source, edits = response["source"], response["edits"]
    if type(source) is dict:
        source = json_text(source)
    validate_update(parent, source)
    before, after = loads(parent), loads(source)
    changed = {p for p in set(before.files) | set(after.files) if before.files.get(p) != after.files.get(p)}
    if not changed or type(edits) is not list or not 1 <= len(edits) <= budget:
        raise ModelResponseValidationError("Empty or over-budget RRSI edit")
    covered, ids = set(), set()
    signals = [("prompt", [r"AGENTS\.md", r"prompts/"]),
               ("context_mgmt", [r"context/"]), ("config", [r"config/"]),
               ("client_tool", [r"tools/"]), ("control_flow", [r"agent\.py", r"runtime/"])]
    diff = harness_diff(parent, source)
    for edit in edits:
        required = {"id", "component", "hypothesis", "targets_mode", "predicted_affected", "retroactive_check", "paths"}
        if (type(edit) is not dict or not required <= set(edit) or set(edit) - required - {"operation"}
                or any(type(edit[k]) is not str or not edit[k].strip()
                       for k in ("id", "component", "hypothesis", "targets_mode", "retroactive_check"))
                or edit["id"] in ids or edit["component"] not in K
                or edit.get("operation", "change") not in ("change", "prune")
                or type(edit["predicted_affected"]) is not list
                or any(type(k) is not str for k in edit["predicted_affected"])
                or type(edit["paths"]) is not list or not edit["paths"]
                or any(type(p) is not str for p in edit["paths"])
                or set(edit["paths"]) - changed):
            raise ModelResponseValidationError("Invalid RRSI mechanism declaration")
        ids.add(edit["id"])
        covered.update(edit["paths"])
        # Native component validation uses the actual diff, not permissions.
        edit["component"] = normalize(edit["component"], diff, signals)
    if covered != changed:
        raise ModelResponseValidationError("RRSI declarations omit changed resources")
    return source, edits, diff


def screen(provider, operation, parent, contract, context, cfg, reserved):
    repair, response = None, None
    for attempt in range(cfg.repair_rounds + 1):
        response = call(provider, operation + f"/edit-{attempt}", contract + "\n" + PROPOSER,
                        {**context, "parent_source": parent, "reserved": reserved, "repair": repair})
        try:
            source, edits, diff = checked_edits(parent, response, context["edit_budget"])
        except ValidationError as exc:
            return {"source": None, "edits": [], "failure": "invalid_edit", "detail": str(exc)}
        hard = [why for pattern, why in CRITIC["GENERIC_PATTERNS"] if re.search(pattern, diff)]
        if hard:
            verdict = {"verdict": "reject", "reasons": hard, "risk_notes": []}
        else:
            verdict = call(provider, operation + f"/critic-{attempt}",
                CRITIC["SYSTEM_TMPL"].format(domain_brief=contract),
                {"diff": diff, "edits": edits})
        if (set(verdict) != {"verdict", "reasons", "risk_notes"}
                or verdict["verdict"] not in ("accept", "reject")
                or any(type(verdict[k]) is not list or any(type(x) is not str for x in verdict[k])
                       for k in ("reasons", "risk_notes"))):
            return {"source": source, "edits": edits, "failure": "invalid_critic", "detail": "Malformed critic output"}
        if verdict["verdict"] == "accept" and reserved and not any(
                e["component"] in context["exploration"]["untried"] for e in edits):
            verdict = {"verdict": "reject", "reasons": ["Reserved exploration component absent"], "risk_notes": []}
        if verdict["verdict"] == "accept":
            try:
                for path, text in loads(source).files.items():
                    if path.endswith(".py"):
                        compile(text, path, "exec")  # Check only; execution stays in the Lab worker.
            except SyntaxError:
                return {"source": source, "edits": edits, "failure": "compile_failed", "detail": "Candidate syntax"}
            return {"source": source, "edits": edits, "diff": diff, "failure": None, "critic": verdict}
        repair = {"candidate": response, "objections": verdict}
    return {"source": source, "edits": edits, "failure": "critic_reject", "critic": verdict,
            "detail": "; ".join(verdict["reasons"])}
