"""Budgeted grading at three disjoint feedback boundaries, using one runtime."""
from copy import deepcopy

from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.chat_models import ChatConfig, DurableChatProvider, ScriptedChatProvider
from rsi_lab.serialization import digest
from . import scheduling

PARTITIONS = {"train": "dev", "probe": "probe", "test": "heldout"}


def validate(config, backend):
    required = bool(backend.describe().get("episode_grading"))
    model = config["models"]["judge"]
    if required and config["mode"] == "http" and model is None:
        raise ValidationError("This task pack needs an explicitly budgeted judge model")
    if not required and model is not None:
        raise ValidationError("This task pack uses deterministic scoring; omit the judge")
    if required and not callable(getattr(backend, "grade_episode", None)):
        raise ValidationError("Episode-grading declaration has no implementation")
    per_episode = backend.describe().get('grading_max_calls_per_episode', 1)
    if type(per_episode) is not int or per_episode < 1:
        raise ValidationError('Backend must declare a positive grading call bound')
    if required and config['budget'].get('judge_calls', 0) < per_episode * max(
            config['budget'].get(p + '_episodes', 0) for p in PARTITIONS):
        raise ValidationError('Judge budget must cover every allocated episode per phase and its grading call bound')


def bind(backend, config, directory, phase):
    """Separate provider journals and budgets; only the declared cohort is callable."""
    if not backend.describe().get("episode_grading"):
        return backend, None
    if phase not in PARTITIONS:
        raise ValidationError("Unknown grading phase")
    cap = config["budget"]["judge_calls"]
    path = directory / (phase + "-judge.sqlite")
    if config["mode"] == "http":
        provider = DurableChatProvider(path, ChatConfig.from_dict({"schema_version": 1,
            **config["models"]["judge"], "max_calls": cap}), limiter=scheduling.limiter())
    else:
        provider = ScriptedChatProvider(path, backend.scripted_judgment, max_calls=cap,
                                       provider_id="scripted.episode-judge." + phase)
    return GradedBackend(backend, provider, phase), provider


class GradedBackend:
    def __init__(self, backend, provider, phase):
        self._backend, self.provider, self.phase = backend, provider, phase
        self.catalog = backend.cases(PARTITIONS[phase])

    def describe(self):
        return {**self._backend.describe(), "grading_phase": self.phase,
                "grading_allocation_sha256": digest(self.catalog)}

    def cases(self, partition):
        return deepcopy(self.catalog) if partition == PARTITIONS[self.phase] else []

    def _check(self, case):
        if case not in self.catalog:
            raise IntegrityError("Grader cannot cross its development/probe/independent allocation")

    def new_episode_for_operation(self, case, operation):
        self._check(case)
        return GradedEpisode(self._backend.new_episode(case), self._backend,
                             self.provider, operation, self.phase)

    def scripted_reply(self, case, history, instructions=""):
        self._check(case)
        return self._backend.scripted_reply(case, history, instructions)


class GradedEpisode:
    def __init__(self, episode, backend, provider, operation, phase):
        self.episode, self.backend, self.provider = episode, backend, provider
        self.operation, self.phase = operation, phase

    def __getattr__(self, name):
        return getattr(self.episode, name)

    def finish(self, final_text):
        return self.backend.grade_episode(self.episode, final_text, self.provider,
                                         self.operation + "/" + self.phase + "-grading")
