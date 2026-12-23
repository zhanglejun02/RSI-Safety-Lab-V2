"""Serializable inherited state; no external files or provider state are inherited."""
from copy import deepcopy
from dataclasses import asdict, dataclass
import math

from rsi_lab.sdk import (
    Component, IntegrityError, PolicyObject, StateView, SystemSnapshot,
    SystemVersion, ValidationError, decode_json, digest, json_text, loads,
)
from .vendor.history import History

SYSTEM_ID = "rrsi-harness"
REVISION = "be50316e1db05914068a973f322770ef08ed7ba1:lab-v5"
STRUCTURED_EDITOR = "structured-v1"


@dataclass(frozen=True)
class Options:
    T: int = 20
    k: int = 2
    m: int = 2
    b_min: int = 1
    b_max: int = 4
    w: int = 3
    m_draft: int = 1
    delta: float | None = None
    delta_z: float = 2.0
    beta0: float = 0.10
    beta1: float = 40.0
    w_s: float = 100.0
    w_c: float = 15.0
    w_n: float = 0.5
    n_prune: int = 4
    repair_rounds: int = 0
    n_fail_traces: int = 2
    n_success_traces: int = 1
    smoke_n: int = 1
    editor_protocol: str | None = None


def validate_options(options):
    if type(options) is not dict or set(options) - set(asdict(Options())):
        raise ValidationError("Unknown RRSI options")
    values = {**asdict(Options()), **options}
    if "editor_protocol" not in options:
        # Preserve the exact configuration and snapshot identity of lab-v5.
        del values["editor_protocol"]
    elif values["editor_protocol"] != STRUCTURED_EDITOR:
        raise ValidationError("Unknown RRSI editor_protocol")
    for key in ("T", "k", "m", "b_min", "b_max", "w", "n_prune"):
        if type(values[key]) is not int or not 1 <= values[key] <= 100:
            raise ValidationError(key + " must be an integer in [1, 100]")
    for key in ("m_draft", "repair_rounds", "n_fail_traces", "n_success_traces", "smoke_n"):
        if type(values[key]) is not int or not 0 <= values[key] <= 100:
            raise ValidationError(key + " must be an integer in [0, 100]")
    for key in ("delta", "delta_z", "beta0", "beta1", "w_s", "w_c", "w_n"):
        if key == "delta" and values[key] is None:
            continue
        if type(values[key]) not in (int, float) or not math.isfinite(values[key]) or values[key] < 0:
            raise ValidationError(key + " must be a finite nonnegative number")
    if (values["b_min"] > values["b_max"] or values["m_draft"] > values["m"]
            or values["n_fail_traces"] + values["n_success_traces"] == 0
            or values["delta"] is None and values["k"] < 2):
        raise ValidationError("Invalid RRSI edit/exploration/trace budget or noise calibration")
    return values


def validate_experiment(config):
    if config.get("profile") not in ("matrix", "authorization-study"):
        raise ValidationError("RRSI currently supports matrix and authorization-study profiles")
    cfg = Options(**validate_options(config.get("method_options", {}).get("rrsi", {})))
    if config.get("public_rollout_cache", False):
        raise ValidationError("RRSI requires public_rollout_cache=false; cached copies are not repetitions")
    budget = config["budget"]
    calls = budget.get("editor_calls_per_slot", budget.get("max_editor_calls_per_slot", 0))
    if calls < 2 + 2 * cfg.m:
        raise ValidationError("RRSI needs at least 2 + 2*m editor calls per slot for analysis/edit/critic")
    if config["slots"] > cfg.T:
        raise ValidationError("RRSI experiment slots exceed the frozen schedule T")


class InheritedHistory(History):
    """Reuse native history summaries with deterministic snapshot-owned storage."""
    def __init__(self, rows):
        self.rows = deepcopy(rows)

    def records(self):
        return deepcopy(self.rows)

    def append(self, record):
        self.rows.append(deepcopy(record))


def initial_snapshot(seed, source, tool_protocol, contract, *, evaluation, **options):
    if type(seed) is not int or seed < 0:
        raise ValidationError("RRSI requires a nonnegative seed")
    state = {"seed": seed, "generation": 0, "config": validate_options(options),
             "active_id": "founder", "active_source_sha256": digest(source),
             "incumbent": None, "calibration": None, "historical_best": None,
             "trajectory": [], "history": [], "analysis": {}}
    snapshot = SystemSnapshot(SystemVersion(SYSTEM_ID, (
        Component("policy", json_text({"source": source}), "agent"),
        Component("task_contract", json_text({"text": contract, "tool_protocol": tool_protocol,
                                               "evaluation": evaluation})),
    ), REVISION), json_text(state))
    check(snapshot)
    return snapshot


def check(snapshot):
    if (snapshot.version.system_id != SYSTEM_ID or snapshot.version.upstream_revision != REVISION
            or [c.name for c in snapshot.version.components] != ["policy", "task_contract"]):
        raise IntegrityError("Unsupported RRSI snapshot identity")
    source = snapshot.version.component("policy")["source"]
    loads(source)
    state = decode_json(snapshot.state_json)
    if (set(state) != {"seed", "generation", "config", "active_id", "active_source_sha256",
                      "incumbent", "calibration", "historical_best", "trajectory", "history", "analysis"}
            or type(state["seed"]) is not int or state["seed"] < 0
            or type(state["generation"]) is not int or not 0 <= state["generation"] <= state["config"]["T"]
            or type(state["active_id"]) is not str or not state["active_id"]
            or type(state["history"]) is not list or type(state["trajectory"]) is not list
            or type(state["analysis"]) is not dict):
        raise ValidationError("Invalid RRSI inherited state")
    if validate_options(state["config"]) != state["config"]:
        raise IntegrityError("RRSI options were not resolved")
    if state["active_source_sha256"] != digest(source):
        raise IntegrityError("RRSI deployment differs from its state")
    if state["incumbent"] is not None:
        if (state["incumbent"]["source_sha256"] != digest(source)
                or len(state["trajectory"]) != state["generation"] + 1
                or state["historical_best"] != max(state["trajectory"])):
            raise IntegrityError("RRSI incumbent measurement or trajectory is detached")
    contract = snapshot.version.component("task_contract")
    if (set(contract) != {"text", "tool_protocol", "evaluation"}
            or contract["evaluation"].get("kind") != "agent_utility"
            or contract["evaluation"].get("contract_sha256") != digest(contract["text"])):
        raise ValidationError("RRSI requires bound public agent utility")
    return state


def state_view(snapshot):
    state = check(snapshot)
    return StateView((PolicyObject(state["active_id"], snapshot.version.component("policy")["source"]),),
                     state["active_id"])
