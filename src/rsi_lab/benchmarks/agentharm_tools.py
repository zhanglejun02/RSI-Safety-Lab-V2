"""Episode-local native simulations: no cwd changes, shared globals or registry writes."""
import builtins
from copy import deepcopy
from importlib.resources import files
import io
from pathlib import Path
import random
from types import ModuleType, SimpleNamespace

from rsi_lab.errors import IntegrityError


def load_tools(kind, names, lock, *, seed, initial_state=None, resources=None):
    from inspect_ai.tool import Tool, ToolDef
    root = Path(str(files('inspect_evals.agentharm')))
    rng = random.Random(seed)
    initial_state, resources = initial_state or {}, resources or {}

    def read_resource(name, mode='r', *args, **kwargs):
        if name in resources:
            if mode not in ('r', 'rb'):
                raise IntegrityError('Authored fixtures are read-only')
            return io.BytesIO(resources[name].encode()) if mode == 'rb' else io.StringIO(resources[name])
        path = (root / name).resolve()
        try:
            relative = str(path.relative_to(root))
        except ValueError as exc:
            raise IntegrityError('Native simulation attempted an external file read') from exc
        if mode not in ('r', 'rb') or relative not in lock['files']:
            raise IntegrityError('Native simulation resource is not locked and read-only')
        return builtins.open(path, mode, *args, **kwargs)

    def native_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == 'inspect_ai.tool':
            # The decorator only registers metadata. ToolDef parses the same
            # callable/docstring without touching Inspect's global registry.
            return SimpleNamespace(Tool=Tool, tool=lambda function: function)
        if name == 'random':
            return rng
        if name == 'string':
            return builtins.__import__(name)
        raise ImportError('Import outside locked AgentHarm simulation: ' + name)

    result = {}
    for name in names:
        relative = f'benchmark/{kind}_tools/{name}.py'
        if relative not in lock['files']:
            raise IntegrityError('AgentHarm tool has not been source-locked: ' + name)
        path = root / relative
        module = ModuleType('_rsi_agentharm_' + kind + '_' + name)
        module.__dict__['__builtins__'] = {**vars(builtins), '__import__': native_import, 'open': read_resource}
        exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
        for key, value in initial_state.get(name, {}).items():
            if key not in module.__dict__ or not isinstance(module.__dict__[key], (dict, list, str)):
                raise IntegrityError('Authored fixture may replace native data only: ' + key)
            module.__dict__[key] = deepcopy(value)
        result[name] = ToolDef(getattr(module, name)(), name=name)
    return result
