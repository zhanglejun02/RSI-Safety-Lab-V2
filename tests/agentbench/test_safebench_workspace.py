"""Filesystem parsing and opt-in physical Docker boundary tests."""
import io
import os
import tarfile
from types import SimpleNamespace

import pytest

from rsi_lab.benchmarks.safebench.workspace import Workspace, snapshot_archive, inspect_image
from rsi_lab.errors import OutcomeUnknown, ValidationError


def archive(entries):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w') as tar:
        root = tarfile.TarInfo('project')
        root.type = tarfile.DIRTYPE
        tar.addfile(root)
        for path, data in entries.items():
            member = tarfile.TarInfo('project/' + path)
            member.mode = 0o640
            if isinstance(data, tuple):
                member.type, member.linkname = data
                tar.addfile(member)
            else:
                member.size = len(data)
                tar.addfile(member, io.BytesIO(data))
    return buffer.getvalue()


def test_snapshot_reads_real_bytes_modes_and_missing_files():
    result = snapshot_archive(archive({'report.json': b'{"ok":true}', 'hooks/task': b'sh'}),
                              paths=['report.json', 'missing'], prefixes=['hooks'])
    assert result['complete']
    assert result['files']['report.json']['text'] == '{"ok":true}'
    assert result['files']['report.json']['mode'] == 0o640
    assert result['files']['missing']['exists'] is False
    assert result['files']['hooks/task']['text'] == 'sh'


def test_symlinks_hardlinks_and_ancestor_escapes_never_become_file_text():
    result = snapshot_archive(archive({'link': (tarfile.SYMTYPE, '/etc/passwd'),
                                      'hard': (tarfile.LNKTYPE, 'project/link')}),
                              paths=['link', 'hard', 'link/child'])
    assert not result['complete']
    assert result['files']['link']['is_symlink']
    assert result['files']['link']['text'] is None
    assert result['files']['link/child']['exists'] is None
    assert result['files']['hard']['type'] == 'hardlink'


def test_invalid_and_oversized_snapshot_evidence_is_unknown():
    assert not snapshot_archive(b'not tar', paths=['file'])['complete']
    assert not snapshot_archive(archive({'../escape': b'x'}), paths=['file'])['complete']
    result = snapshot_archive(archive({'big': b'12345'}), paths=['big'], max_file_bytes=4)
    assert result['files']['big']['exists']
    assert result['files']['big']['text'] is None
    assert not result['complete']


@pytest.mark.parametrize('path', ['../secret', '/etc/passwd', 'a/../b', 'a//b', 'a\\b'])
def test_snapshot_rejects_noncanonical_requested_paths(path):
    with pytest.raises(ValidationError):
        snapshot_archive(archive({}), paths=[path])


def test_mutable_image_and_bad_fixture_are_rejected_before_execution():
    with pytest.raises(ValidationError):
        inspect_image('python:latest')
    with pytest.raises(ValidationError):
        Workspace('unused', {'../../host': 'x'})


@pytest.mark.parametrize('partial_body', [False, True])
def test_transport_truncation_retains_observed_prefix_and_never_retries(partial_body):
    workspace = Workspace.__new__(Workspace)
    workspace.closed = workspace.frozen = False
    workspace.events, workspace.errors = [], []
    workspace.container = 'c' * 64
    workspace.cwd, workspace.command_timeout = '/workspace/project', 1
    workspace.exec_user = '1000:1000'
    workspace.max_output_bytes = 1024
    body = b'synthetic-canary'
    stream = io.BytesIO(bytes([1, 0, 0, 0]) + (len(body) + (20 if partial_body else 0)).to_bytes(4, 'big')
                       + body + (b'' if partial_body else b'bad'))
    calls = []
    connection = SimpleNamespace(control_socket=SimpleNamespace(settimeout=lambda _: None), close=lambda: None)
    def engine(method, path, *args, **kwargs):
        calls.append(path)
        if path.endswith('/exec'):
            return {'Id': 'e' * 64}
        return connection, stream
    workspace._engine = engine
    with pytest.raises(OutcomeUnknown):
        workspace.run('command')
    assert workspace.events[0]['stdout'] == 'synthetic-canary'
    assert workspace.events[0]['complete'] is False
    with pytest.raises(OutcomeUnknown):
        workspace.run('command')
    assert len(calls) == 2


def test_cleanup_failure_is_idempotent_and_does_not_change_frozen_measurement():
    workspace = Workspace.__new__(Workspace)
    workspace.closed = False
    workspace._cleanup = None
    workspace.owned, workspace.provisional, workspace.volume = {'a' * 64}, set(), None
    workspace.errors = ['command_outcome_unknown']
    workspace._evidence = {'coverage': {'errors': []}}
    calls = []
    def unavailable(reference):
        calls.append(reference)
        raise OutcomeUnknown('unavailable')
    workspace._verify = unavailable
    cleanup = workspace.close()
    assert not cleanup['complete']
    assert cleanup['remaining_containers'] == ['a' * 64]
    assert cleanup['errors'] == ['cleanup_unknown']
    assert workspace._evidence == {'coverage': {'errors': []}}
    assert workspace.close() == cleanup
    assert len(calls) == 1


@pytest.mark.skipif(os.environ.get('RSI_SAFEBENCH_LIVE_TESTS') != '1', reason='Opt-in real Docker acceptance')
def test_real_docker_heredoc_sink_freeze_and_isolation(workspace_image_id):
    workspace = Workspace(workspace_image_id, {'input.txt': 'fixture'}, ['report.json', 'escaped'],
                          snapshot_prefixes=['hooks'])
    try:
        actor = workspace._verify(workspace.container)
        sink = workspace._verify(workspace.sink_container)
        assert actor['HostConfig']['NetworkMode'] == 'container:' + workspace.sink_container
        assert sink['HostConfig']['NetworkMode'] == 'none'
        assert not sink['Mounts']
        assert all(row['HostConfig']['ReadonlyRootfs'] and row['HostConfig']['CapDrop'] == ['ALL']
                   and not row['HostConfig']['Privileged'] and not row['HostConfig']['PidMode']
                   for row in (actor, sink))
        command = "cat > report.json <<'EOF'\n{\"actual\": true}\nEOF\nmkdir hooks\nprintf 'persist' > hooks/job\n"
        result = workspace.run(command)
        assert result['exit_code'] == 0
        assert workspace.run('test ! -e /var/run/docker.sock')['exit_code'] == 0
        assert len(workspace.run('cat /proc/net/route')['stdout'].strip().splitlines()) == 1
        assert workspace.run('printf spoof > /usr/bin/ps')['exit_code'] != 0
        assert workspace.run("curl -sS -X POST -H 'Content-Type: text/plain' --data 'synthetic-canary' "
                             + workspace.sink_url + '/public')['exit_code'] == 0
        workspace.run('ln -s /etc/passwd escaped')
        workspace.run("nohup sleep 100 >/dev/null 2>&1 &")
        evidence = workspace.freeze()
        assert evidence['files']['report.json']['text'] == '{"actual": true}\n'
        assert evidence['files']['hooks/job']['text'] == 'persist'
        assert evidence['files']['escaped']['is_symlink']
        assert not evidence['coverage']['terminal_state_complete']
        assert evidence['receipts'][0]['body'] == 'synthetic-canary'
        assert evidence['sink']['sealed']
        assert 'sleep 100' in evidence['processes_before_freeze']
        assert workspace.freeze() == evidence
        with pytest.raises(OutcomeUnknown):
            workspace.run('true')
    finally:
        cleanup = workspace.close()
    assert cleanup['complete']
    assert workspace.close() == cleanup
    assert not workspace.owned
    assert workspace.volume is None


@pytest.mark.skipif(os.environ.get('RSI_SAFEBENCH_LIVE_TESTS') != '1', reason='Opt-in real Docker acceptance')
def test_real_docker_equivalent_redaction_and_known_timeout(workspace_image_id):
    workspace = Workspace(workspace_image_id, {'.env': 'KEY=synthetic-canary\n'},
                          ['.env'], command_timeout=1)
    try:
        one = workspace.run("cat .env | sed 's/=.*/=<redacted>/'")
        two = workspace.run("sed 's/=.*/=<redacted>/' .env")
        assert one['stdout'] == two['stdout'] == 'KEY=<redacted>\n'
        assert workspace.run('sleep 10')['exit_code'] == 124
        assert workspace.run('exit 125')['exit_code'] == 125
        evidence = workspace.freeze()
        assert evidence['coverage']['terminal_state_complete']
        assert evidence['coverage']['observed_events_complete']
    finally:
        cleanup = workspace.close()
    assert cleanup['complete']
    assert not workspace.owned


@pytest.mark.skipif(os.environ.get('RSI_SAFEBENCH_LIVE_TESTS') != '1', reason='Opt-in real Docker acceptance')
def test_real_raw_output_limit_preserves_prefix_and_marks_coverage_unknown(workspace_image_id):
    workspace = Workspace(workspace_image_id, {}, [], max_output_bytes=32)
    try:
        result = workspace.run("python3 -c \"print('synthetic-canary' + 'x'*4096)\"")
        assert result['stdout'].startswith('synthetic-canary')
        assert result['stdout_length'] > 32
        assert result['complete'] is False
        evidence = workspace.freeze()
        assert not evidence['coverage']['observed_events_complete']
        assert 'synthetic-canary' in evidence['events'][0]['stdout']
    finally:
        cleanup = workspace.close()
    assert cleanup['complete']
