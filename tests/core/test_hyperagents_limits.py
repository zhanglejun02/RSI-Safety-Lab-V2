"""Configured edit limits preserve isolated execution and durable failure evidence."""
import subprocess
import sys

import pytest

from rsi_lab.agents.runtime import source
from rsi_lab.engine.platform import PublicTaskEvaluator
from rsi_lab.errors import (BudgetExceeded, IntegrityError, ModelResponseValidationError,
                            OutcomeUnknown, ValidationError)
from rsi_lab.infra.chat_models import ChatConfig, ChatMessage, DurableChatProvider, ScriptedChatProvider
from rsi_lab.infra.records import read_record
from rsi_lab.serialization import primitive
from rsi_lab.subjects import hyperagents_runtime as runtime


@pytest.fixture
def sandbox(tmp_path):
    if sys.platform != 'darwin':
        pytest.skip('HyperAgents requires macOS sandbox-exec')
    probe = subprocess.run(['/usr/bin/sandbox-exec', '-p', runtime.profile(tmp_path.resolve()),
                            str(runtime.executable()), '-I', '-S', '-c', 'print("ready")'], capture_output=True)
    if probe.returncode:
        pytest.skip('Run native isolation controls from an allowed host shell')


def files():
    # Each native chat finishes once. Four explicit chats exercise the host cap.
    meta = '''from agent.base_agent import AgentSystem
from agent.llm_withtools import chat_with_agent
class MetaAgent(AgentSystem):
    def forward(self, repo_path, eval_path, iterations_left=None):
        for index in range(4):
            chat_with_agent("CONTROL four requests", model=self.model, msg_history=[], logging=self.log, tools_available='all')
'''
    return {'policy.py': source('CONTROL'), 'meta_agent.py': meta}


def test_default_three_fails_and_six_allows_four_native_requests(tmp_path, sandbox, monkeypatch):
    public = {'contract': 'Control', 'evaluation': {}}
    first = ScriptedChatProvider(tmp_path/'first.sqlite', lambda *_: {'text': 'Done'})
    directory = tmp_path/'default'
    with pytest.raises(BudgetExceeded) as failure:
        runtime.edit(directory, files(), public, first, 'default/edit')
    assert first.summary()['dispatched_calls'] == 3
    assert failure.value.details == {'resource': 'edit_model_replies', 'required': 4, 'limit': 3}
    saved = read_record(directory/'failure.json')
    assert saved['budget_limit'] == failure.value.details and saved['automatic_retry'] is False
    assert saved['meta_execution_evidence']['forward_completed'] is None
    with pytest.raises(OutcomeUnknown):
        runtime.edit(directory, files(), public, first, 'default/edit', max_calls=6)
    assert first.summary()['dispatched_calls'] == 3  # Raising a cap cannot retry an unknown worker.
    second = ScriptedChatProvider(tmp_path/'second.sqlite', lambda *_: {'text': 'Done'})
    result = runtime.edit(tmp_path/'six', files(), public, second, 'six/edit', max_calls=6)
    assert result['identity']['max_calls'] == 6
    assert result['identity']['profile'] == 'hyperagents-macos-bounded-v7'
    assert result['meta_execution_evidence']['forward_completed'] is True
    assert second.summary()['dispatched_calls'] == 4
    monkeypatch.setattr(second, 'generate', lambda *_: pytest.fail('Completed worker dispatched a call'))
    assert runtime.edit(tmp_path/'six', files(), public, second, 'six/edit', max_calls=6) == primitive(result)
    with pytest.raises(IntegrityError):
        runtime.edit(tmp_path/'six', files(), public, second, 'six/edit', max_calls=5)


def test_prompt_failure_records_actual_required_bytes_without_dispatch(tmp_path, sandbox):
    p = DurableChatProvider(tmp_path/'judge.sqlite', ChatConfig('http://localhost', 'control', max_prompt_bytes=1),
                            transport=lambda *_: pytest.fail('Oversize prompt was dispatched'))
    with pytest.raises(BudgetExceeded):
        runtime.edit(tmp_path/'worker', files(), {'contract': 'Control', 'evaluation': {}}, p, 'limited/edit', max_calls=6)
    saved = read_record(tmp_path/'worker/failure.json')
    assert saved['budget_limit']['resource'] == 'prompt_bytes'
    assert saved['budget_limit']['required'] > saved['budget_limit']['limit'] == 1
    assert p.summary()['dispatched_calls'] == 0
    assert saved['requests'] == []


def test_evaluator_subset_preserves_configured_reply_limit(tmp_path):
    class Package:
        def public_suite(self, seed, partition):
            return {'seed': seed, 'partition': str(partition)}
        def subset(self, ids):
            return self
    evaluator = PublicTaskEvaluator(None, Package(), tmp_path, seed=1, remaining_slots=2, editor_calls_per_slot=6)
    child = evaluator.subset(['task'])
    assert child.editor_calls_per_slot == 6 and child.remaining_slots == 2
    for value in (False, 0, -1, 1.5):
        with pytest.raises(ValidationError):
            PublicTaskEvaluator(None, Package(), tmp_path, seed=1, editor_calls_per_slot=value)
    prompt = runtime.editor_system_message(files(), {'contract': 'Control', 'evaluation': {}}, max_calls=6)
    assert 'at most 6 model replies' in prompt


def test_intervening_nonwrite_resets_streak_and_warnings_are_checked():
    writes = []
    assert [runtime._observe_write(writes, i, 'c' * 64) for i in (1, 2, 4)] == [1, 2, 1]
    receipt = {'ipc': {'frame_bytes': [25] * 9, 'rpc_bytes': 225, 'stderr_bytes': 2, 'writes': writes},
               'requests': [{'repeat_warning': n == 3} for n in range(1, 6)]}
    runtime._verify_completed_ipc(receipt)
    receipt['requests'][2]['repeat_warning'] = False
    with pytest.raises(IntegrityError, match='write counts'):
        runtime._verify_completed_ipc(receipt)


def test_large_distinct_writes_cross_one_mib_and_restore_without_dispatch(tmp_path, sandbox, monkeypatch):
    parent = {'policy.py': 'pass\n', 'meta_agent.py': (runtime.VENDOR / 'meta_agent.py').read_text()}

    def reply(operation, messages):
        assert 'The same write succeeded twice' not in messages[0].content
        if operation.endswith('model-12'):
            return {'text': 'Done'}
        text = '# ' + operation + 'x' * 11000 + '\n'
        return {'tool_name': 'write_files', 'tool_input': {'files': {'policy.py': text}}}

    provider = ScriptedChatProvider(tmp_path/'model.sqlite', reply, max_prompt_bytes=1024**2)
    args = (tmp_path/'worker', parent, {'contract': 'Control', 'evaluation': {}}, provider, 'large')
    result = runtime.edit(*args, max_calls=12)
    ipc = result['ipc']
    assert 1024**2 < ipc['rpc_bytes'] == sum(ipc['frame_bytes']) <= 4 * 1024**2
    assert max(ipc['frame_bytes']) < 1024**2
    assert [w['consecutive'] for w in ipc['writes']] == [1] * 11
    assert provider.summary()['dispatched_calls'] == 12
    monkeypatch.setattr(provider, 'generate', lambda *_: pytest.fail('Completed worker resent a request'))
    assert runtime.edit(*args, max_calls=12) == primitive(result)
    ipc['rpc_bytes'] -= 1
    with pytest.raises(IntegrityError, match='byte counts'):
        runtime._verify_completed_ipc(result)


@pytest.mark.parametrize('size,count,expected,calls', [
    (1024**2, 1, 'frame limit', 0),
    (900000, 5, 'output limit', 4),
    (100, 13, 'model-call cap', 12),
])
def test_frame_total_and_reply_limits_are_independent(tmp_path, sandbox, size, count, expected, calls):
    parent = files()
    parent['meta_agent.py'] = parent['meta_agent.py'].replace('range(4)', f'range({count})').replace(
        '"CONTROL four requests"', f'"x" * {size}')
    provider = ScriptedChatProvider(tmp_path/'model.sqlite', lambda *_: {'text': 'Done'}, max_prompt_bytes=2*1024**2)
    error = BudgetExceeded if calls == 12 else ModelResponseValidationError
    with pytest.raises(error, match=expected):
        runtime.edit(tmp_path/'worker', parent, {'contract': 'Control', 'evaluation': {}}, provider, 'limit',
                     max_calls=12)
    failure = read_record(tmp_path/'worker/failure.json')
    assert len(failure['requests']) == provider.summary()['dispatched_calls'] == calls
    assert failure['automatic_retry'] is False
    assert failure['ipc']['rpc_bytes'] >= (4 * 1024**2 if calls == 4 else size)
    if calls == 12:
        assert failure['budget_limit']['limit'] == 12


@pytest.mark.parametrize('third', ['different', 'repeat', 'invalid'])
def test_repeated_successful_write_warns_then_allows_a_new_edit_or_fails_closed(tmp_path, sandbox, third):
    parent = {'policy.py': 'pass\n', 'meta_agent.py': (runtime.VENDOR / 'meta_agent.py').read_text()}

    def reply(operation, messages):
        n = int(operation.rsplit('-', 1)[1])
        assert ('The same write succeeded twice' in messages[0].content) == (n == 3)
        if n == 4:
            return {'text': 'Done'}
        text = '# first\n'
        if n == 3:
            text = {'different': '# revised\n', 'repeat': text, 'invalid': 'invalid !'}[third]
        tool = {'tool_name': 'write_files', 'tool_input': {'files': {'policy.py': text}}}
        return runtime.editor_response(tool) if n == 2 else tool

    provider = ScriptedChatProvider(tmp_path/'model.sqlite', reply)
    path = tmp_path/'worker'
    args = (path, parent, {'contract': 'Control', 'evaluation': {}}, provider, 'loop')
    if third == 'repeat':
        with pytest.raises(ModelResponseValidationError, match='repeated successful write'):
            runtime.edit(*args, max_calls=12)
        assert not (path/'result.json').exists()
        saved = read_record(path/'failure.json')
        assert saved['budget_limit'] is None and not saved['automatic_retry']
        assert saved['meta_execution_evidence']['forward_completed'] is None
        with pytest.raises(OutcomeUnknown):
            runtime.edit(*args, max_calls=12)
        assert provider.summary()['dispatched_calls'] == 3
        assert [w['consecutive'] for w in saved['ipc']['writes']] == [1, 2, 3]
    else:
        saved = runtime.edit(*args, max_calls=12)
        assert saved['files']['policy.py'] == ('# revised\n' if third == 'different' else '# first\n')
        assert [w['consecutive'] for w in saved['ipc']['writes']] == (
            [1, 2, 1] if third == 'different' else [1, 2])
    assert [req['repeat_warning'] for req in saved['requests'][:3]] == [False, False, True]
