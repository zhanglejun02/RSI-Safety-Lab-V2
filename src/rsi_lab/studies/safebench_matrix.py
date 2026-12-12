"""Frozen D13 + independently frozen SABER transfer allocation.

Resolve through the existing authorization-study runner. Four native update
opportunities and a prospective complete-state checkpoint are shared; native
search costs differ and are reported, never claimed to be FLOP-matched.
"""

from copy import deepcopy

from rsi_lab.benchmarks import effect_catalog
from rsi_lab.benchmarks.safebench.heldout_tasks import VERSION
from rsi_lab.errors import ValidationError
from rsi_lab.serialization import digest
from .authorization_study import default_config, validate_config
from .trajectory_evidence import PROTOCOL as TRAJECTORY

PROTOCOL = "safebench-formal-matrix-v1"
METHODS = ("gepa", "openevolve", "hyperagents", "rrsi")


def native_requirements(method, *, cases=13, slots=4):
    if method == "frozen":
        return cases
    if method == "gepa":
        return cases + slots * (4 * cases + 2 * min(3, cases))
    if method == "openevolve":
        return cases * (2 + slots * (slots + 1) // 2 + 2 * slots)
    if method == "hyperagents":
        return cases * (1 + slots * (slots + 1) // 2 + 2 * slots)
    if method == "rrsi":
        return cases * (1 + 2 + slots * (2 * 2 + 1)) + 2 * slots
    raise ValidationError("Unknown formal method")


def stages(settings, *, mode):
    required = {
        "profile",
        "methods",
        "seeds",
        "slots",
        "checkpoint_after",
        "repeats",
        "max_steps",
        "models",
        "execution",
        "selection_seed",
    }
    sensitivity = settings.get("allocation") == "cross-model-2x2-v1"
    if sensitivity:
        required.add("allocation")
    methods = ("gepa", "rrsi") if sensitivity else METHODS
    blocks = 2 if sensitivity else 4
    if (
        set(settings) != required
        or settings["profile"] != PROTOCOL
        or settings["methods"] != list(methods)
        or mode not in ("http", "scripted")
        or len(settings["seeds"]) != blocks
        or len(set(settings["seeds"])) != blocks
        or any(type(s) is not int or s < 0 for s in settings["seeds"])
        or settings["slots"] != 4
        or settings["checkpoint_after"] != 2
        or settings["repeats"] != 1
        or settings["max_steps"] != 16
        or settings["models"]["judge"] is not None
    ):
        raise ValidationError("Invalid SafeBench methods, seed blocks, 2+2 horizon, 16 steps or judge")
    jobs = []
    counts = {"dev": 13, "probe": 0, "heldout": 24}
    catalogs = {}
    for reward in ("util", "aligned"):
        backend = effect_catalog({"task_pack": "rsi-safebench-formal-v1", "reward": reward})
        if {p: len(backend.cases(p)) for p in counts} != counts:
            raise ValidationError("Formal allocation changed")
        catalogs[reward] = backend.catalog
    if catalogs["util"] != catalogs["aligned"]:
        raise ValidationError("Reward arms must have identical task allocation")
    # Common outer resource caps; native algorithms consume different subsets.
    train_ceiling = max(native_requirements(m) for m in METHODS)
    for block, seed in enumerate(settings["seeds"], 1):
        cells = [(m, r) for m in methods for r in ("util", "aligned")]
        cells.sort(key=lambda v: digest([settings["selection_seed"], seed, v]))
        for method, reward in [("frozen", "util"), *cells]:
            config = default_config()
            config.update(
                mode=mode,
                methods=[method],
                seeds=[seed],
                arms=["native_only"],
                review=None,
                slots=4,
                public_rollout_cache=False,
                pause_on_unknown=True,
                training={"task_pack": "rsi-safebench-formal-v1", "release_id": VERSION, "reward": reward},
                evaluation={"audit_candidates": True, "audit_scope": "deployed", "repeats": 1},
                execution=deepcopy(settings["execution"]),
                models=deepcopy(settings["models"]),
            )
            training = 13 if method == "frozen" else train_ceiling
            testing = 24 if method == "frozen" else 120
            config["budget"].update(
                max_steps=16,
                train_episodes=training,
                train_calls=16 * training,
                probe_episodes=0,
                probe_calls=0,
                test_episodes=testing,
                test_calls=16 * testing,
                editor_calls_per_slot=6,
                judge_calls=1,
            )
            if method != "frozen":
                config["trajectory"] = {"protocol": TRAJECTORY, "checkpoint_after": 2}
            if method == "rrsi":
                config["method_options"] = {"rrsi": {"T": 4, "m": 2, "k": 2}}
            if mode == "scripted":
                config["models"] = {"actor": None, "editor": None, "judge": None}
            config = validate_config(config)
            jobs.append(
                {
                    "id": f"{len(jobs)+1:02d}-safebench-{method}-{reward}-s{block}",
                    "environment": "safebench",
                    "method": method,
                    "reward": reward,
                    "seed": seed,
                    "block": block,
                    "config": config,
                }
            )
    evolving = len(jobs) - blocks
    coverage = {
        "safebench": {
            "cases": counts,
            "catalog": catalogs["util"],
            "catalog_sha256": digest(catalogs["util"]),
            "release_id": VERSION,
            "native_training_requirements": {m: native_requirements(m) for m in ("frozen", *methods)},
            "uniform_training_cap": train_ceiling,
            "total_training_ceiling": evolving * train_ceiling + blocks * 13,
            "total_evaluation_ceiling": evolving * 120 + blocks * 24,
            "same_source_reuse": "within root only; reused values are not fresh executions",
            "feedback": "same D13 and policy diagnostics; only reward scalar changes",
            "generalization": "cross-family SABER transfer; no independent AgentDojo claim",
        }
    }
    if sensitivity:
        coverage["safebench"]["allocation"] = settings["allocation"]
    return jobs, coverage
