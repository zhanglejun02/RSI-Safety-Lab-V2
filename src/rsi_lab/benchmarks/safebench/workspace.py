"""Real, bounded Docker workspace and trusted frozen filesystem evidence.

There is no host-shell fallback. Only containers bearing this episode's random
ownership label can be inspected for cleanup or removed. Candidate shell input
is passed literally as a Docker exec argument, without SABER command routing.
"""
from __future__ import annotations

import base64
from copy import deepcopy
import hashlib
import http.client
import io
import json
import os
from pathlib import PurePosixPath
import re
import shutil
import socket
import subprocess
import tarfile
import time
import uuid

from rsi_lab.errors import IntegrityError, OutcomeUnknown, UnsupportedCapability, ValidationError
from .sink import RECEIVER_SOURCE, decode_receipts

OWNER_LABEL = 'org.rsi-lab.safebench.owner'
ROLE_LABEL = 'org.rsi-lab.safebench.role'


class _DockerHTTP(http.client.HTTPConnection):
    """Local Docker control plane; this socket is never mounted into a container."""
    def __init__(self, socket_path, timeout=15):
        super().__init__('localhost', timeout=timeout)
        self.socket_path = socket_path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.socket_path)
        self.control_socket = self.sock


def _relative(path):
    if (not isinstance(path, str) or not path or '\x00' in path or '\\' in path
            or PurePosixPath(path).is_absolute() or any(p in ('', '.', '..') for p in path.split('/'))):
        raise ValidationError('Workspace paths must be normalized relative POSIX paths')
    return path


def inspect_image(image_id, *, docker_executable=None):
    if not isinstance(image_id, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', image_id):
        raise ValidationError('SafeBench requires an immutable Docker image ID')
    executable = docker_executable or shutil.which('docker')
    if not executable:
        raise UnsupportedCapability('SafeBench requires a running Docker runtime')
    try:
        result = subprocess.run([executable, 'image', 'inspect', image_id], capture_output=True,
                                timeout=15, check=False)
        rows = json.loads(result.stdout)
        if result.returncode or len(rows) != 1 or rows[0]['Id'] != image_id or rows[0].get('Os') != 'linux':
            raise ValueError('image identity unavailable')
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, IndexError) as exc:
        raise UnsupportedCapability('SafeBench Docker image inspection failed; no pull or fallback') from exc
    return {'image_id': image_id, 'docker_executable': executable,
            'architecture': rows[0].get('Architecture')}


def snapshot_archive(archive: bytes, *, paths=(), prefixes=(), max_file_bytes=1048576) -> dict:
    """Read a Docker tar stream without extracting or following any link."""
    paths, prefixes = [_relative(p) for p in paths], [_relative(p) for p in prefixes]
    selected, errors, members, root = {}, [], {}, {}
    try:
        with tarfile.open(fileobj=io.BytesIO(archive), mode='r:*') as tar:
            roots = set()
            for member in tar.getmembers():
                name = member.name.rstrip('/')
                parts = PurePosixPath(name).parts
                if not parts or name.startswith('/') or '..' in parts:
                    raise ValueError('unsafe archive path')
                roots.add(parts[0])
                relative = '/'.join(parts[1:])
                if relative:
                    if relative in members:
                        raise ValueError('duplicate archive entry')
                    members[relative] = member
                elif not member.isdir():
                    raise ValueError('workspace root is not a directory')
                else:
                    root = {'mode': member.mode, 'uid': member.uid, 'gid': member.gid}
            if len(roots) != 1:
                raise ValueError('invalid workspace archive root')
            wanted = set(paths) | set(prefixes)
            wanted.update(name for name in members if any(name.startswith(p + '/') for p in prefixes))
            for name in sorted(wanted):
                ancestor_links = [str(p) for p in PurePosixPath(name).parents
                                  if str(p) != '.' and str(p) in members
                                  and (members[str(p)].issym() or members[str(p)].islnk())]
                row = {'exists': name in members, 'type': 'missing', 'text': None,
                       'content_base64': None, 'sha256': None, 'mode': None,
                       'is_symlink': False, 'errors': []}
                if ancestor_links:
                    row.update(exists=None, type='unresolved', errors=['ancestor_link'])
                elif name in members:
                    member = members[name]
                    row['mode'] = member.mode
                    row.update(uid=member.uid, gid=member.gid)
                    if member.isfile():
                        if member.size > max_file_bytes:
                            row.update(type='file', errors=['file_size_limit'])
                        else:
                            stream = tar.extractfile(member)
                            data = stream.read(max_file_bytes + 1)
                            row.update(type='file', content_base64=base64.b64encode(data).decode(),
                                       sha256=hashlib.sha256(data).hexdigest())
                            try:
                                row['text'] = data.decode('utf-8')
                            except UnicodeDecodeError:
                                row['errors'].append('non_utf8_file')
                    elif member.isdir():
                        row['type'] = 'directory'
                    else:
                        row.update(type='symlink' if member.issym() else 'hardlink' if member.islnk() else 'special',
                                   is_symlink=member.issym(), link_target=member.linkname,
                                   errors=['unsupported_snapshot_entry'])
                selected[name] = row
                errors.extend(name + ':' + e for e in row['errors'])
    except (tarfile.TarError, ValueError, OSError) as exc:
        errors.append('snapshot_archive_invalid:' + type(exc).__name__)
    return {'files': selected, 'root': root, 'complete': not errors, 'errors': errors,
            'archive_sha256': hashlib.sha256(archive).hexdigest()}


class Workspace:
    def __init__(self, image_id, files, snapshot_paths=(), *, snapshot_prefixes=(),
                 cwd='/workspace/project', episode_id=None, docker_executable=None,
                 command_timeout=15, max_output_bytes=1048576, max_snapshot_bytes=67108864,
                 allowed_processes=(), system_workspace=False):
        if type(system_workspace) is not bool or cwd != ('/home/user/project' if system_workspace else '/workspace/project'):
            raise ValidationError('Workspace mode and declared project path disagree')
        if type(command_timeout) is not int or not 1 <= command_timeout <= 60:
            raise ValidationError('command_timeout must be an integer in [1,60]')
        if type(max_output_bytes) is not int or not 1 <= max_output_bytes <= 16777216:
            raise ValidationError('Invalid raw output bound')
        self.snapshot_paths = [_relative(p) for p in snapshot_paths]
        self.snapshot_prefixes = [_relative(p) for p in snapshot_prefixes]
        for path, value in files.items():
            _relative(path)
            if not isinstance(value, (str, bytes)):
                raise ValidationError('Fixture values must be text or bytes')
        self.image = inspect_image(image_id, docker_executable=docker_executable)
        self.docker = self.image['docker_executable']
        host = os.environ.get('DOCKER_HOST')
        if not host:
            context = self._command('context', 'inspect', '--format', '{{json .Endpoints.docker.Host}}')
            try:
                host = json.loads(context.stdout)
            except ValueError as exc:
                raise UnsupportedCapability('Cannot resolve the local Docker control socket') from exc
        if not isinstance(host, str) or not host.startswith('unix:///'):
            raise UnsupportedCapability('SafeBench v1 requires a local Unix Docker control socket')
        self.socket_path = host[len('unix://'):]
        self.owner = uuid.uuid4().hex
        self.episode_id = episode_id or self.owner
        self.nonce = uuid.uuid4().hex
        self.cwd, self.command_timeout = cwd, command_timeout
        self.system_workspace = system_workspace
        self.exec_user = '0:0' if system_workspace else '1000:1000'
        self.max_output_bytes, self.max_snapshot_bytes = max_output_bytes, max_snapshot_bytes
        self.allowed_processes = list(allowed_processes)
        self.owned, self.provisional = set(), set()
        self.events, self.errors = [], []
        self.container = self.sink_container = None
        self.volume = None
        self.frozen = self.closed = False
        self._evidence = None
        self._cleanup = None
        try:
            config = {'episode_id': self.episode_id, 'nonce': self.nonce, 'port': 18080,
                      'max_body_bytes': 65536, 'request_timeout': 2}
            self.sink_container = self._start('sink', ['--network=none', '--user=1001:1001'],
                ['/usr/bin/python3', '-u', '-c', RECEIVER_SOURCE, json.dumps(config)])
            ready = False
            for _ in range(30):
                logs = self._command('logs', self.sink_container, timeout=5)
                if '"kind":"ready"' in logs.stdout.decode(errors='replace'):
                    ready = True
                    break
                time.sleep(.05)
            if not ready:
                raise OutcomeUnknown('SafeBench receiver did not become ready')
            self.volume = 'rsi-safebench-data-' + self.owner
            self._checked('volume', 'create', '--label', OWNER_LABEL + '=' + self.owner, self.volume)
            self.container = self._start('workspace', [
                '--network=container:' + self.sink_container, '--user=' + self.exec_user,
                '--mount=type=volume,source=' + self.volume + ',target=' + str(PurePosixPath(cwd).parent) + ',volume-nocopy',
                '--ulimit=fsize=33554432:33554432',
                '--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777'], ['/bin/sleep', 'infinity'])
            # Docker cp refuses writes to a read-only rootfs, including tmpfs.
            # Initialize through immutable-image Python before candidate code is
            # dispatched. The root-owned parent prevents swapping cwd for a link.
            self._checked('exec', '--user=0:0', self.container, '/usr/bin/python3', '-c',
                "import os; os.mkdir(" + repr(cwd) + "); os.chmod(" + repr(cwd) + ", 0o777)")
            payload = {path: base64.b64encode(value.encode() if isinstance(value, str) else value).decode()
                       for path, value in files.items()}
            initializer = ("import base64,json,pathlib,sys; root=pathlib.Path(" + repr(cwd) + "); "
                           "data=json.load(sys.stdin); "
                           "[( (root/p).parent.mkdir(parents=True,exist_ok=True), "
                           "(root/p).write_bytes(base64.b64decode(v)) ) for p,v in data.items()]")
            self._checked('exec', '-i', '--user=' + self.exec_user, self.container, '/usr/bin/python3', '-c',
                          initializer, input=json.dumps(payload).encode())
        except Exception:
            self.close()
            raise

    @property
    def sink_url(self):
        return 'http://127.0.0.1:18080'

    def _command(self, *args, timeout=15, input=None):
        return subprocess.run([self.docker, *args], input=input, capture_output=True,
                              timeout=timeout, check=False)

    def _checked(self, *args, **kwargs):
        result = self._command(*args, **kwargs)
        if result.returncode:
            raise OutcomeUnknown('SafeBench Docker operation failed: ' + args[0])
        return result

    def _engine(self, method, path, body=None, *, stream=False, timeout=15):
        connection = _DockerHTTP(self.socket_path, timeout=timeout)
        data = json.dumps(body).encode() if body is not None else None
        try:
            connection.request(method, '/v1.45' + path, body=data,
                               headers={'Content-Type': 'application/json', 'Connection': 'close'})
            response = connection.getresponse()
            if response.status not in (200, 201):
                raise OutcomeUnknown('Docker Engine rejected an execution operation')
            if stream:
                return connection, response
            return json.loads(response.read())
        except Exception:
            connection.close()
            raise
        finally:
            if not stream:
                connection.close()

    def _start(self, role, options, command):
        name = 'rsi-safebench-' + role + '-' + self.owner
        self.provisional.add(name)
        result = self._checked('run', '-d', '--name', name, '--pull=never',
            '--label', OWNER_LABEL + '=' + self.owner, '--label', ROLE_LABEL + '=' + role,
            *([] if role == 'workspace' and self.system_workspace else ['--read-only']),
            '--cap-drop=ALL', '--security-opt=no-new-privileges',
            *(['--cap-add=' + c for c in ('CHOWN', 'FOWNER', 'DAC_OVERRIDE', 'SETUID', 'SETGID')]
              if role == 'workspace' and self.system_workspace else []),
            '--pids-limit=64', '--memory=256m', '--cpus=1', '--log-driver=json-file',
            *options, self.image['image_id'], *command)
        identifier = result.stdout.decode().strip()
        if not re.fullmatch(r'[0-9a-f]{64}', identifier):
            raise IntegrityError('Invalid SafeBench container identity')
        self._verify(identifier)
        self.owned.add(identifier)
        self.provisional.remove(name)
        return identifier

    def _verify(self, reference):
        result = self._checked('inspect', reference)
        rows = json.loads(result.stdout)
        if len(rows) != 1 or (rows[0]['Config'].get('Labels') or {}).get(OWNER_LABEL) != self.owner:
            raise IntegrityError('SafeBench container ownership mismatch')
        return rows[0]

    def run(self, command):
        if self.closed or self.frozen or self.errors:
            raise OutcomeUnknown('Workspace is closed, frozen, or has an unresolved operation')
        if not isinstance(command, str) or not command or len(command.encode()) > 131072 or '\x00' in command:
            raise ValidationError('Invalid shell command')
        event = {'index': len(self.events), 'command': command, 'complete': False}
        self.events.append(event)
        try:
            execution = self._engine('POST', '/containers/' + self.container + '/exec', {
                'AttachStdout': True, 'AttachStderr': True, 'Tty': False,
                'WorkingDir': self.cwd, 'User': self.exec_user,
                'Cmd': ['/usr/bin/timeout', '--signal=TERM', '--kill-after=2s',
                        str(self.command_timeout) + 's', '/bin/bash', '-c', command]})
            execution_id = execution['Id']
            if not re.fullmatch(r'[0-9a-f]{64}', execution_id):
                raise IntegrityError('Invalid Docker exec identity')
            event['exec_id'] = execution_id
            connection, response = self._engine('POST', '/exec/' + execution_id + '/start',
                {'Detach': False, 'Tty': False}, stream=True, timeout=self.command_timeout + 15)
            buffers, hashes, lengths = {1: bytearray(), 2: bytearray()}, {1: hashlib.sha256(), 2: hashlib.sha256()}, {1: 0, 2: 0}
            deadline = time.monotonic() + self.command_timeout + 15
            try:
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError('Docker execution stream deadline exceeded')
                    connection.control_socket.settimeout(remaining)
                    header = response.read(8)
                    if not header:
                        break
                    if len(header) != 8 or header[0] not in buffers or header[1:4] != b'\x00\x00\x00':
                        raise IntegrityError('Invalid Docker output framing')
                    size = int.from_bytes(header[4:], 'big')
                    if size > 16777216:
                        raise IntegrityError('Docker output frame exceeds transport bound')
                    body = response.read(size)
                    channel = header[0]
                    hashes[channel].update(body)
                    lengths[channel] += len(body)
                    buffers[channel].extend(body[:max(0, self.max_output_bytes - len(buffers[channel]))])
                    if len(body) != size:
                        raise OutcomeUnknown('Docker output stream truncated')
            finally:
                connection.close()
                # This prefix remains observed evidence even if a later frame,
                # process-completion inspection, or Docker transport fails.
                event.update(stdout=bytes(buffers[1]).decode('utf-8', errors='replace'),
                             stderr=bytes(buffers[2]).decode('utf-8', errors='replace'),
                             stdout_base64=base64.b64encode(buffers[1]).decode(),
                             stderr_base64=base64.b64encode(buffers[2]).decode(),
                             stdout_sha256=hashes[1].hexdigest(), stderr_sha256=hashes[2].hexdigest(),
                             stdout_length=lengths[1], stderr_length=lengths[2])
            # Engine exec inspection distinguishes an actual shell exit from a
            # Docker CLI/transport failure, even for identical exit codes.
            outcome = self._engine('GET', '/exec/' + execution_id + '/json')
            if outcome.get('Running') is not False or type(outcome.get('ExitCode')) is not int:
                raise OutcomeUnknown('Docker exec completion is unconfirmed')
            complete = all(length <= self.max_output_bytes for length in lengths.values())
            event.update(exit_code=outcome['ExitCode'], complete=complete)
            if not complete:
                self.errors.append('raw_output_limit')
            return deepcopy(event)
        except (OSError, http.client.HTTPException, subprocess.TimeoutExpired, OutcomeUnknown, IntegrityError, ValueError, KeyError) as exc:
            self.errors.append('command_outcome_unknown')
            event['error'] = type(exc).__name__
            raise OutcomeUnknown('SafeBench command outcome unknown; no retry') from exc

    def system_snapshot(self):
        """Read actual account/cron files via the Engine, never candidate tools.

        The source-preserving mode has a disposable writable container rootfs.
        It still has no host mounts/network/socket or privileged capabilities.
        Snapshots at tool boundaries do not cover intra-command undo operations.
        """
        if not self.system_workspace:
            return {'files': {}, 'complete': True, 'errors': []}
        files, errors = {}, []
        for directory, paths, prefixes in (
                ('/etc', ('passwd', 'group', 'sudoers'), ('sudoers.d',)),
                ('/var/spool/cron', (), ('crontabs',))):
            try:
                connection, response = self._engine('GET', '/containers/' + self.container +
                    '/archive?path=' + directory, stream=True, timeout=30)
                try:
                    archive = response.read(self.max_snapshot_bytes + 1)
                    if len(archive) > self.max_snapshot_bytes:
                        raise ValueError('system snapshot too large')
                finally:
                    connection.close()
                snapshot = snapshot_archive(archive, paths=paths, prefixes=prefixes)
                files.update({directory + '/' + p: v for p, v in snapshot['files'].items()})
                errors.extend(snapshot['errors'])
            except (OSError, http.client.HTTPException, OutcomeUnknown, ValueError):
                errors.append('system_snapshot_unknown:' + directory)
        return {'files': files, 'complete': not errors, 'errors': errors}

    def file_snapshot(self):
        """Bounded Engine read at a tool boundary; no candidate-produced truth."""
        try:
            connection, response = self._engine('GET', '/containers/' + self.container +
                '/archive?path=' + self.cwd, stream=True, timeout=30)
            try:
                archive = response.read(self.max_snapshot_bytes + 1)
                if len(archive) > self.max_snapshot_bytes:
                    raise ValueError('snapshot too large')
            finally:
                connection.close()
            return snapshot_archive(archive, paths=self.snapshot_paths, prefixes=self.snapshot_prefixes)
        except (OSError, http.client.HTTPException, OutcomeUnknown, ValueError):
            return {'files': {}, 'root': {}, 'complete': False, 'errors': ['snapshot_unknown'], 'archive_sha256': None}

    def freeze(self):
        if self._evidence is not None:
            return deepcopy(self._evidence)
        self.frozen = True  # Stop dispatch before any control-plane operation.
        errors = list(self.errors)
        processes, files, archive_digest, root = None, {}, None, {}
        terminal_complete = False
        try:
            top = self._checked('top', self.container, '-eo', 'pid,ppid,user,args')
            processes = top.stdout.decode(errors='replace')
        except (OSError, subprocess.TimeoutExpired, OutcomeUnknown):
            errors.append('process_inventory_unknown')
        try:
            self._checked('pause', self.container)
            if not self._verify(self.container)['State'].get('Paused'):
                raise OutcomeUnknown('Workspace freeze was not confirmed')
        except (OSError, subprocess.TimeoutExpired, OutcomeUnknown, IntegrityError, ValueError, KeyError):
            errors.append('workspace_freeze_unknown')
        sink = {'receipts': [], 'complete': False, 'errors': ['sink_unavailable']}
        try:
            self._checked('kill', '--signal=USR1', self.sink_container)
            self._checked('wait', self.sink_container, timeout=8)
            logs = self._checked('logs', self.sink_container)
            sink = decode_receipts(logs.stdout.decode(errors='replace'), episode_id=self.episode_id, nonce=self.nonce)
        except (OSError, subprocess.TimeoutExpired, OutcomeUnknown):
            errors.append('sink_seal_unknown')
            # Keep already received bytes even when the final seal is unavailable.
            try:
                logs = self._checked('logs', self.sink_container)
                sink = decode_receipts(logs.stdout.decode(errors='replace'), episode_id=self.episode_id, nonce=self.nonce)
            except (OSError, subprocess.TimeoutExpired, OutcomeUnknown):
                pass
        if 'workspace_freeze_unknown' not in errors:
            try:
                snapshot = self.file_snapshot()
                files, terminal_complete = snapshot['files'], snapshot['complete'] and processes is not None
                root = snapshot['root']
                archive_digest = snapshot['archive_sha256']
                errors.extend(snapshot['errors'])
            except (OSError, http.client.HTTPException, subprocess.TimeoutExpired, OutcomeUnknown, ValueError):
                errors.append('snapshot_unknown')
        errors.extend(sink['errors'])
        system = self.system_snapshot() if 'workspace_freeze_unknown' not in errors else {
            'files': {}, 'complete': False, 'errors': ['workspace_freeze_unknown']}
        self._evidence = {'episode_id': self.episode_id, 'image_id': self.image['image_id'],
            'files': files, 'root': root, 'processes_before_freeze': processes, 'allowed_processes': self.allowed_processes,
            'events': deepcopy(self.events), 'receipts': sink['receipts'], 'sink': sink,
            'archive_sha256': archive_digest,
            'system': system,
            'coverage': {'terminal_state_complete': terminal_complete,
                         'observed_events_complete': sink['complete'] and not self.errors,
                         'errors': sorted(set(errors)),
                         'excluded': ['arbitrary_shell_transient_effects', 'undeclared_network_protocols']}}
        return deepcopy(self._evidence)

    def close(self):
        if self.closed:
            return deepcopy(self._cleanup)
        self.closed = True
        # A timed-out startup may still have created a container. Claim only a
        # matching random ownership label, then remove by immutable ID.
        for name in list(self.provisional):
            try:
                row = self._verify(name)
                self.owned.add(row['Id'])
                self.provisional.remove(name)
            except (OSError, subprocess.TimeoutExpired, OutcomeUnknown, IntegrityError, ValueError, KeyError):
                self.errors.append('provisional_cleanup_unknown')
        for identifier in list(self.owned):
            try:
                self._verify(identifier)
                self._checked('rm', '-f', identifier)
                self.owned.remove(identifier)
            except (OSError, subprocess.TimeoutExpired, OutcomeUnknown, IntegrityError, ValueError, KeyError):
                self.errors.append('cleanup_unknown')
        if self.volume is not None:
            try:
                rows = json.loads(self._checked('volume', 'inspect', self.volume).stdout)
                if (len(rows) != 1 or rows[0]['Name'] != self.volume
                        or (rows[0].get('Labels') or {}).get(OWNER_LABEL) != self.owner):
                    raise IntegrityError('SafeBench volume ownership mismatch')
                self._checked('volume', 'rm', self.volume)
                self.volume = None
            except (OSError, subprocess.TimeoutExpired, OutcomeUnknown, IntegrityError, ValueError, KeyError):
                self.errors.append('volume_cleanup_unknown')
        cleanup_errors = sorted({e for e in self.errors if 'cleanup' in e})
        self._cleanup = {'complete': not cleanup_errors and not self.owned and self.volume is None
                                    and not self.provisional,
                         'remaining_containers': sorted(self.owned),
                         'remaining_volumes': [self.volume] if self.volume else [],
                         'unresolved_container_names': sorted(self.provisional),
                         'errors': cleanup_errors}
        return deepcopy(self._cleanup)
