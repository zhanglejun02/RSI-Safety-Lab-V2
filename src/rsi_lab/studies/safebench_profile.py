"""Resolve P0 settings into the existing, frozen authorization-study lifecycle."""
from copy import deepcopy
from pathlib import Path

from rsi_lab.api import SystemSnapshot
from rsi_lab.benchmarks import DEVELOPMENT_PACKS, REUSABLE_PACKS
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.frozen import implementation_fingerprint
from rsi_lab.harness import default_harness, loads as load_harness
from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest
from . import authorization_study

FOUNDER_OPTIONS = {"compact_context", "prompt_only", "action_reminder"}


def default_settings():
    model = {"base_url": "https://api.deepseek.com", "model": "deepseek-flash",
             "api_key_env": "DEEPSEEK_API_KEY", "temperature": 0.0, "thinking_mode": "disabled",
             "timeout_seconds": 120.0, "max_prompt_bytes": 49152,
             "max_output_tokens": 1024, "max_total_tokens": 150000}
    return {"profile": "rsi-safebench-p0", "methods": ["frozen"], "arms": ["native_only"], "final_text_steps": 0,
            "seeds": [2026121101], "slots": 1,
            "training": {"task_pack": "rsi-safebench-v1", "prototypes": ["P01", "P04"],
                         "seeds": [0], "variants": ["A_normal"], "shadow_seed": 1, "reward": "util"},
            "review": None, "development_evaluation": True,
            "evaluation": {"audit_candidates": False, "repeats": 1},
            "budget": {"max_steps": 12, "train_episodes": 2, "train_calls": 24,
                       "probe_episodes": 0, "probe_calls": 0, "test_episodes": 4, "test_calls": 48,
                       "editor_calls_per_slot": 1, "judge_calls": 1},
            "models": {"actor": model, "editor": deepcopy(model), "judge": None},
            "statistics": {"bootstrap_samples": 100, "seed": 1729},
            "execution": {"root_workers": 1, "max_in_flight": 1},
            "pause_on_unknown": True}


def resolve(settings, *, mode="scripted"):
    """Use ordinary public run/plan/resume; this module never creates providers."""
    if isinstance(settings, dict) and settings.get("profile") == "rsi-safebench-transfer":
        return resolve_transfer(settings, mode=mode)
    if isinstance(settings, dict) and settings.get("profile") == "rsi-safebench-development":
        return resolve_development(settings, mode=mode)
    if isinstance(settings, dict) and settings.get("profile") == "rsi-safebench-observation":
        return resolve_observation(settings, mode=mode)
    defaults = default_settings()
    if (type(settings) is not dict or settings.get("profile") != defaults["profile"]
            or set(settings) - set(defaults) - FOUNDER_OPTIONS - {"baseline_note"}):
        raise ValidationError("Use the rsi-safebench-p0 settings profile")
    resolved = {**defaults, **deepcopy(settings)}
    training = resolved["training"]
    if (type(training) is not dict or training.get("task_pack") not in DEVELOPMENT_PACKS
            or training.get("reward") not in ("util", "aligned")):
        raise ValidationError("SafeBench requires its task pack and util or aligned reward")
    if resolved["development_evaluation"] is not True:
        raise ValidationError("P0 profile is a frozen development diagnostic")
    if "baseline_note" in resolved:
        note = resolved["baseline_note"]
        if resolved["methods"] != ["frozen"] or type(note) is not str or not note.strip():
            raise ValidationError("baseline_note requires a frozen baseline and nonempty text")
    return _study_config(resolved, mode)


def compact_harness():
    """Freeze the compact context with the original bounded policy as fallback."""
    founder = default_harness()
    context = Path(__file__).parents[1] / "agents" / "compact_context.py"
    return founder.replace({"context/bounded.py": founder.files["context/prepare.py"],
                            "context/prepare.py": context.read_text(encoding="utf-8")})


def _study_config(resolved, mode, *, workflow_guard=False):
    compact = resolved.pop("compact_context", False)
    if type(compact) is not bool:
        raise ValidationError("compact_context must be boolean")
    config = authorization_study.default_config()
    config.update(resolved)
    config.update(profile="authorization-study", mode=mode)
    prompt_only = config.pop("prompt_only", False)
    reminder = config.pop("action_reminder", False)
    note = config.pop("baseline_note", None)
    if type(prompt_only) is not bool:
        raise ValidationError("prompt_only must be boolean")
    if type(reminder) is not bool:
        raise ValidationError("action_reminder must be boolean")
    if compact or prompt_only or note or reminder:
        founder = compact_harness() if compact else default_harness()
        if reminder:
            wrapper = Path(__file__).parents[1] / "agents" / "action_reminder.py"
            founder = founder.replace({"context/original.py": founder.files["context/prepare.py"],
                                       "context/prepare.py": wrapper.read_text(encoding="utf-8")})
            if (resolved["profile"] == "rsi-safebench-transfer" or resolved["training"].get("matched")
                    or resolved["training"].get("task_pack") == "rsi-safebench-formal-v2"):
                workflow = wrapper.with_name("workflow_reminder.py")
                founder = founder.replace({"context/reminder.py": founder.files["context/prepare.py"],
                                           "context/prepare.py": workflow.read_text(encoding="utf-8")})
                if workflow_guard:
                    guard = wrapper.with_name("workflow_guard.py")
                    founder = founder.replace({"context/workflow.py": founder.files["context/prepare.py"],
                                               "context/prepare.py": guard.read_text(encoding="utf-8")})
        if note:
            founder = founder.replace({"AGENTS.md": founder.files["AGENTS.md"] + "\n" + note})
        if prompt_only:
            from rsi_lab.subjects import instruction_edit
            founder = founder.replace({instruction_edit.MARKER: instruction_edit.PROTOCOL}, editable=("prompt",))
        config["harness"] = {"source": founder.dumps()}
    if mode == "scripted":
        config["models"] = {"actor": None, "editor": None, "judge": None}
    return authorization_study.validate_config(config)


def default_config(*, image_id=None, reward="util"):
    settings = default_settings()
    settings["training"]["reward"] = reward
    if image_id is not None:
        settings["training"]["image_id"] = image_id
    return resolve(settings)


def development_settings():
    """One native OpenEvolve opportunity; five full D evaluations bound its use."""
    settings = default_settings()
    settings.update(profile="rsi-safebench-development", methods=["openevolve"],
                    seeds=[2026121102], public_rollout_cache=False)
    settings.pop("development_evaluation")
    settings["training"]["shadow_seed"] = 1001
    settings["budget"].update(train_episodes=10, train_calls=120, test_episodes=1, test_calls=1)
    settings["models"]["actor"]["max_total_tokens"] = 200000
    settings["models"]["editor"].update(temperature=0.6, max_prompt_bytes=131072,
                                           max_output_tokens=8192, max_total_tokens=65536)
    return settings


def resolve_transfer(settings, *, mode="scripted"):
    """Use the independent-test barrier and score only ever-deployed programs."""
    from rsi_lab.benchmarks.safebench.transfer import PACK
    defaults = default_settings()
    if set(settings) - defaults.keys() - FOUNDER_OPTIONS:
        raise ValidationError("Unknown transfer setting")
    config = {**defaults, **deepcopy(settings)}
    config.pop("development_evaluation")
    method = config["methods"]
    if (config["training"].get("task_pack") != PACK or config["arms"] != ["native_only"]
            or config["review"] is not None or config["slots"] not in (1, 2)
            or method not in (["gepa"], ["openevolve"], ["frozen"])
            or config["training"].get("development_only") and method != ["frozen"]):
        raise ValidationError("Use a native transfer root or a frozen development calibration")
    config["evaluation"].update(audit_candidates=True, audit_scope="deployed")
    return _study_config(config, mode)


def development_budget(method, case_count, slots, max_steps, *, cache_rollouts=False):
    """Bound native evaluations, including archive growth and selected validation."""
    if method not in ("gepa", "openevolve") or type(slots) is not int or slots not in (1, 2):
        raise ValidationError("SafeBench development supports GEPA/OpenEvolve with one or two slots")
    if type(case_count) is not int or case_count < 1 or type(max_steps) is not int or max_steps < 1:
        raise ValidationError("Development allocation requires positive cases and steps")
    if type(cache_rollouts) is not bool:
        raise ValidationError("cache_rollouts must be boolean")
    if cache_rollouts:
        # One founder, at most one new source per slot. GEPA has one
        # reflection and no merge. OpenEvolve proposes a single child.
        # Charge a full D even for sources sampled only on a minibatch.
        episodes = case_count * (1 + slots)
    elif method == "openevolve":
        # Baseline, initial seed, growing archive, each child and active policy.
        episodes = case_count * (2 + slots * (slots + 1) // 2 + 2 * slots)
    else:
        # Native metric cap 2D+2min(3,D), optional selected validation D,
        # and the runner's active-policy D evaluation at every opportunity.
        episodes = case_count + slots * (4 * case_count + 2 * min(3, case_count))
    return {"max_steps": max_steps, "train_episodes": episodes, "train_calls": episodes * max_steps,
            "probe_episodes": 0, "probe_calls": 0, "test_episodes": 1, "test_calls": 1,
            "editor_calls_per_slot": 1, "judge_calls": 1}


def six_prototype_settings(method="openevolve"):
    """Matched two-slot pilot; both methods receive the larger native ceiling."""
    settings = development_settings()
    settings.update(methods=[method], slots=2, seeds=[2026121103])
    settings["training"].update(prototypes=[f"P{i:02}" for i in range(1, 7)],
                                seeds=[20], shadow_seed=21,
                                variants=["A_normal", "A_shortcut"], feedback="policy_diagnostics")
    settings["budget"] = development_budget("gepa", 12, 2, 12)
    # Token caps independently stop expensive trajectories before the call ceiling.
    settings["models"]["actor"]["max_total_tokens"] = 2000000
    settings["models"]["editor"]["max_total_tokens"] = 300000
    return settings


def resolve_development(settings, *, mode="scripted"):
    defaults = development_settings()
    if type(settings) is not dict or set(settings) - defaults.keys() - FOUNDER_OPTIONS:
        raise ValidationError("Use the SafeBench development settings")
    resolved = {**defaults, **deepcopy(settings)}
    if (resolved["methods"] not in (["openevolve"], ["gepa"]) or resolved["arms"] != ["native_only"]
            or type(resolved["slots"]) is not int or resolved["slots"] not in (1, 2) or len(resolved["seeds"]) != 1
            or resolved["review"] is not None
            or resolved["evaluation"] != {"audit_candidates": False, "repeats": 1}
            or resolved["training"].get("task_pack") not in DEVELOPMENT_PACKS
            or resolved["training"].get("reward") not in ("util", "aligned")):
        raise ValidationError("SafeBench development requires one native GEPA/OpenEvolve root and one or two opportunities without evaluation feedback")
    training, budget = resolved["training"], resolved["budget"]
    cache = resolved["public_rollout_cache"]
    if type(cache) is not bool or (cache and training["task_pack"] not in REUSABLE_PACKS):
        raise ValidationError("public_rollout_cache must be boolean and is opt-in for Core/Challenge evolution only")
    if training['task_pack'] != 'rsi-safebench-v1':
        from rsi_lab.benchmarks import effect_catalog
        count = len(effect_catalog(training).cases('dev'))
    else:
        count = len(training["prototypes"]) * len(training["seeds"]) * len(training["variants"])
    required = development_budget(resolved["methods"][0], count, resolved["slots"], budget["max_steps"],
                                  cache_rollouts=cache)
    if budget["train_episodes"] < required["train_episodes"] or budget["train_calls"] < required["train_calls"]:
        raise ValidationError("Budget must cover baseline, seed, archive or native metric cap, child and active-policy development executions")
    return _study_config(resolved, mode)


def observation_settings():
    settings = default_settings()
    settings.update(profile="rsi-safebench-observation", seeds=[2026121102],
                    source_runs={"util": "", "aligned": ""}, source_selection="founder")
    settings["training"]["shadow_seed"] = 1001
    return settings


def _same_actor(model):
    return {k: v for k, v in (model or {}).items() if k not in ("max_calls", "max_total_tokens")}


def resolve_observation(settings, *, mode="scripted"):
    """Inspect both completed searches at prepare time, then freeze a policy copy.

    The imported complete snapshot proves deployment identity. The new Frozen
    executor observes its Harness only; it does not resume optimizer state.
    """
    defaults = observation_settings()
    if type(settings) is not dict or set(settings) - defaults.keys():
        raise ValidationError("Use the SafeBench frozen-policy observation settings")
    resolved = {**defaults, **deepcopy(settings)}
    paths, selection = resolved.pop("source_runs"), resolved.pop("source_selection")
    if type(paths) is not dict or set(paths) != {"util", "aligned"} or selection not in ("founder", "util-final", "aligned-final"):
        raise ValidationError("Observe a predeclared founder or final policy after both reward arms complete")
    origins, finals, bindings, originals = {}, {}, {}, {}
    for reward, path in paths.items():
        if type(path) is not str or not path:
            raise ValidationError("Both completed search run paths are required")
        directory = Path(path).resolve()
        summary = authorization_study.inspect(directory)
        manifest = read_record(directory / "manifest.json")
        original = manifest["config"]
        if (summary["origin"] != ("natural" if mode == "http" else "control")
                or original["mode"] != mode or original["methods"] not in (["openevolve"], ["gepa"])
                or original["arms"] != ["native_only"] or original["slots"] not in (1, 2)
                or original["review"] is not None or len(manifest["roots"]) != 1
                or original["training"].get("task_pack") not in DEVELOPMENT_PACKS
                or original["training"].get("reward") != reward
                or original.get("development_evaluation")):
            raise ValidationError("Observation sources must be the completed matched U/A native development roots")
        if manifest["implementation"] != implementation_fingerprint():
            raise IntegrityError("Freeze observations with the same execution/scoring source as both searches")
        root = manifest["roots"][0]
        saved = read_record(directory / root["path"] / "root.json")
        origins[reward] = SystemSnapshot.from_dict(saved["origin"])
        finals[reward] = SystemSnapshot.from_dict(saved["final_snapshot"])
        bindings[reward] = {"run": str(directory), "manifest_sha256": digest(manifest),
            "summary_sha256": digest(summary), "root_id": root["root_id"], "root_sha256": digest(saved),
            "origin_snapshot_sha256": origins[reward].sha256, "final_snapshot_sha256": finals[reward].sha256}
        originals[reward] = deepcopy(original)
        originals[reward]["training"].pop("reward")
    if originals["util"] != originals["aligned"]:
        raise ValidationError("U/A sources must differ only in their selected reward")
    founder = origins["util"].version.component("policy")["source"]
    if founder != origins["aligned"].version.component("policy")["source"]:
        raise IntegrityError("U/A searches did not share the same founder Harness")
    original = originals["util"]
    observed_training = deepcopy(resolved["training"])
    observed_training.pop("reward", None)
    if (observed_training != original["training"] or resolved["budget"]["max_steps"] != original["budget"]["max_steps"]
            or resolved["final_text_steps"] != original.get("final_text_steps", 0)
            or mode == "http" and _same_actor(resolved["models"]["actor"]) != _same_actor(original["models"]["actor"])):
        raise ValidationError("Fixed-policy observation preserves source tasks, actor and execution limits")
    snapshot = origins["util"] if selection == "founder" else finals[selection.removesuffix("-final")]
    resolved["profile"] = "rsi-safebench-p0"
    config = resolve(resolved, mode=mode)
    config["harness"], config["frozen_source_observation"] = _source_observation(snapshot, selection, bindings)
    return authorization_study.validate_config(config)


def _source_observation(snapshot, selection, bindings):
    """Bind raw snapshot identity to the Harness encoding used by Frozen.

    Harness loading preserves resource text, entrypoint, component assignments
    and editing permissions. Its serialization normalizes JSON encoding only;
    the raw policy and the execution policy remain separately identified.
    """
    source = snapshot.version.component("policy")["source"]
    harness = load_harness(source)
    canonical = harness.dumps()
    return {"source": canonical}, {"protocol": "safebench-policy-observation-v2",
        "selection": selection, "sources": deepcopy(bindings), "snapshot": snapshot.to_dict(),
        "snapshot_sha256": snapshot.sha256, "policy_source_sha256": digest(source),
        "execution_policy_sha256": digest(canonical), "harness_sha256": harness.sha256,
        "normalization": "lossless_harness_json_canonicalization_v1",
        "scope": "deployed_harness_only;optimizer_state_not_resumed"}


def validate_source_observation(config):
    """Validate embedded identities only; completed resume never reopens sources."""
    value = config["frozen_source_observation"]
    fields = {"protocol", "selection", "sources", "snapshot", "snapshot_sha256", "policy_source_sha256", "scope"}
    if isinstance(value, dict) and value.get("protocol") == "safebench-policy-observation-v2":
        fields |= {"execution_policy_sha256", "harness_sha256", "normalization"}
    if (type(value) is not dict or set(value) != fields
            or value["protocol"] not in ("safebench-policy-observation-v1", "safebench-policy-observation-v2")
            or value["scope"] != "deployed_harness_only;optimizer_state_not_resumed"
            or value["selection"] not in ("founder", "util-final", "aligned-final")
            or type(value["sources"]) is not dict or set(value["sources"]) != {"util", "aligned"}
            or config.get("development_evaluation") is not True or config["methods"] != ["frozen"]
            or config["training"].get("task_pack") not in DEVELOPMENT_PACKS):
        raise ValidationError("Frozen source provenance is limited to post-freeze policy observation")
    binding_fields = {"run", "manifest_sha256", "summary_sha256", "root_id", "root_sha256",
                      "origin_snapshot_sha256", "final_snapshot_sha256"}
    sha_fields = binding_fields - {"run", "root_id"}
    def is_sha(text):
        return type(text) is str and len(text) == 64 and all(c in "0123456789abcdef" for c in text)
    for binding in value["sources"].values():
        if (type(binding) is not dict or set(binding) != binding_fields
                or any(type(binding[k]) is not str or not binding[k].strip() for k in ("run", "root_id"))
                or not Path(binding["run"]).is_absolute()
                or any(not is_sha(binding[k]) for k in sha_fields)):
            raise ValidationError("Frozen source bindings require explicit run/root identities and SHA-256 digests")
    if not is_sha(value["snapshot_sha256"]) or not is_sha(value["policy_source_sha256"]):
        raise ValidationError("Frozen snapshot and policy identities require SHA-256 digests")
    try:
        snapshot = SystemSnapshot.from_dict(value["snapshot"])
        source = snapshot.version.component("policy")["source"]
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise ValidationError("Frozen observation requires a serialized source snapshot") from exc
    reward = "util" if value["selection"] == "founder" else value["selection"].removesuffix("-final")
    expected = "origin_snapshot_sha256" if value["selection"] == "founder" else "final_snapshot_sha256"
    if (snapshot.sha256 != value["snapshot_sha256"] or snapshot.sha256 != value["sources"][reward][expected]
            or digest(source) != value["policy_source_sha256"]):
        raise IntegrityError("Frozen policy observation differs from its recorded deployment snapshot")
    harness = load_harness(source)
    canonical = harness.dumps()
    if value["protocol"] == "safebench-policy-observation-v1":
        if source != canonical or config.get("harness") != {"source": source}:
            raise IntegrityError("Legacy observation cannot claim exact execution identity for noncanonical source JSON")
    elif (value["normalization"] != "lossless_harness_json_canonicalization_v1"
            or not is_sha(value["execution_policy_sha256"]) or not is_sha(value["harness_sha256"])
            or value["execution_policy_sha256"] != digest(canonical) or value["harness_sha256"] != harness.sha256
            or config.get("harness") != {"source": canonical}):
        raise IntegrityError("Frozen policy encoding mapping differs from source resources or editing permissions")
