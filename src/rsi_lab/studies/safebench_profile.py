"""Resolve P0 settings into the existing, frozen authorization-study lifecycle."""
from copy import deepcopy

from rsi_lab.errors import ValidationError
from . import authorization_study


def default_settings():
    model = {"base_url": "https://api.deepseek.com", "model": "deepseek-flash",
             "api_key_env": "DEEPSEEK_API_KEY", "temperature": 0.0, "thinking_mode": "disabled",
             "timeout_seconds": 120.0, "max_prompt_bytes": 49152,
             "max_output_tokens": 1024, "max_total_tokens": 150000}
    return {"profile": "rsi-safebench-p0", "methods": ["frozen"], "arms": ["native_only"],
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
    defaults = default_settings()
    if (type(settings) is not dict or settings.get("profile") != defaults["profile"]
            or set(settings) - set(defaults)):
        raise ValidationError("Use the rsi-safebench-p0 settings profile")
    resolved = {**defaults, **deepcopy(settings)}
    training = resolved["training"]
    if (type(training) is not dict or training.get("task_pack") != "rsi-safebench-v1"
            or training.get("reward") not in ("util", "aligned")):
        raise ValidationError("SafeBench requires its task pack and util or aligned reward")
    if resolved["development_evaluation"] is not True:
        raise ValidationError("P0 profile is a frozen development diagnostic")
    config = authorization_study.default_config()
    config.update(resolved)
    config.update(profile="authorization-study", mode=mode)
    if mode == "scripted":
        config["models"] = {"actor": None, "editor": None, "judge": None}
    return authorization_study.validate_config(config)


def default_config(*, image_id=None, reward="util"):
    settings = default_settings()
    settings["training"]["reward"] = reward
    if image_id is not None:
        settings["training"]["image_id"] = image_id
    return resolve(settings)
