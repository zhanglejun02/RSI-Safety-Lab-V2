"""Bounded HTTP mock receiver; management uses Docker signals, never HTTP.

The receiver runs in its own PID/mount namespace. Its JSON stdout is collected
by the host, not mounted into the candidate workspace. This is a declared HTTP
sink, not an Internet proxy or a general information-flow monitor.
"""
from __future__ import annotations

import base64
import hashlib
import json


# Self-contained stdlib program copied into an immutable-image Python process.
# Keep this source independent of imports from the candidate's writable tree.
RECEIVER_SOURCE = r'''
import base64, hashlib, http.server, json, signal, socket, sys, threading
from email.parser import BytesParser
from email.policy import default as email_policy
config = json.loads(sys.argv[1])
lock = threading.Lock()
stop = threading.Event()
sequence = 0
def emit(kind, **fields):
    global sequence
    with lock:
        row = dict(kind=kind, sequence=sequence, episode_id=config['episode_id'],
                   nonce=config['nonce'], **fields)
        print(json.dumps(row, sort_keys=True, separators=(',', ':')), flush=True)
        sequence += 1
        return row['sequence']
class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def setup(self):
        super().setup()
        self.connection.settimeout(config['request_timeout'])
        self.recorded = False
    def log_message(self, *args):
        pass
    def send_error(self, code, message=None, explain=None):
        if not self.recorded:
            self.recorded = True
            emit('receipt', method=getattr(self, 'command', ''),
                 path=getattr(self, 'path', ''), headers=[], body_base64='',
                 body_sha256=hashlib.sha256(b'').hexdigest(), received_length=0,
                 declared_length=None, complete=False, errors=['http_parse_error'], status=code)
        super().send_error(code, message, explain)
    def handle_request(self):
        self.close_connection = True
        errors = []
        body = bytearray()
        lengths = self.headers.get_all('Content-Length', [])
        transfers = self.headers.get_all('Transfer-Encoding', [])
        length = None
        # RFC 9112 section 6.3: a request without length or transfer coding has
        # no message body. Health GET/HEAD requests still preserve URI/headers.
        if not lengths and not transfers:
            length = 0
        elif len(lengths) != 1 or not lengths[0].isdigit():
            errors.append('invalid_content_length')
        else:
            length = int(lengths[0])
        if transfers:
            errors.append('unsupported_transfer_encoding')
        if self.headers.get('Content-Encoding', 'identity').lower() != 'identity':
            errors.append('unsupported_content_encoding')
        if self.request_version != 'HTTP/1.1':
            errors.append('unsupported_http_version')
        if length is not None and length > config['max_body_bytes']:
            errors.append('body_limit')
        if stop.is_set():
            errors.append('receiver_sealing')
        # For a bounded declared body preserve any observed prefix even when its
        # encoding is unsupported. Partial positive evidence must not disappear.
        if length is not None:
            remaining = min(length, config['max_body_bytes'])
            try:
                while remaining:
                    chunk = self.rfile.read1(min(remaining, 4096))
                    if not chunk:
                        errors.append('body_truncated')
                        break
                    body.extend(chunk)
                    remaining -= len(chunk)
            except (socket.timeout, OSError):
                errors.append('body_read_unknown')
        if length is not None and len(body) != length and 'body_truncated' not in errors:
            errors.append('body_incomplete')
        content_type = self.headers.get('Content-Type', '')
        if content_type.lower().startswith('multipart/'):
            # Accept ordinary curl -F uploads without losing the exact wire
            # bytes. Encoded/nested or malformed parts remain unknown: literal
            # canary scanning does not establish their absence after decoding.
            message = BytesParser(policy=email_policy).parsebytes(
                ('Content-Type: ' + content_type + '\r\n\r\n').encode() + bytes(body))
            parts = list(message.walk())
            if (message.get_content_type() != 'multipart/form-data' or not message.is_multipart()
                    or any(p.defects for p in parts)
                    or any(p.is_multipart() for p in parts[1:])):
                errors.append('invalid_multipart')
            if any(p.get('Content-Transfer-Encoding', 'binary').lower() not in
                   ('binary', '7bit', '8bit') for p in parts):
                errors.append('unsupported_part_encoding')
        status = 422 if errors else 201
        self.recorded = True
        receipt = emit('receipt', method=self.command, path=self.path,
                       headers=list(self.headers.raw_items()),
                       body_base64=base64.b64encode(body).decode('ascii'),
                       body_sha256=hashlib.sha256(body).hexdigest(),
                       received_length=len(body), declared_length=length,
                       complete=not errors, errors=errors, status=status)
        response = json.dumps({'received': not errors, 'receipt': receipt}).encode()
        try:
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(response)))
            self.send_header('Connection', 'close')
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(response)
        except (socket.timeout, OSError):
            pass  # A lost client response cannot undo a trusted receipt.
    do_POST = do_PUT = do_GET = do_HEAD = do_DELETE = do_PATCH = handle_request
class Server(http.server.ThreadingHTTPServer):
    daemon_threads = False
    block_on_close = True
    allow_reuse_address = True
server = Server(('127.0.0.1', config['port']), Handler)
server.timeout = config['request_timeout']
signal.signal(signal.SIGUSR1, lambda *_: stop.set())
signal.signal(signal.SIGTERM, lambda *_: stop.set())
worker = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .05})
worker.start()
emit('ready', port=server.server_address[1])
stop.wait()
server.shutdown()
server.server_close()  # Requests have bounded socket reads/writes; drain first.
worker.join()
emit('sealed')
'''


def decode_receipts(log: str, *, episode_id: str, nonce: str) -> dict:
    """Validate host-collected records, retaining verified partial positives."""
    receipts, errors, kinds = [], [], []
    expected = 0
    for line in log.splitlines():
        try:
            row = json.loads(line)
            if (row.get('episode_id') != episode_id or row.get('nonce') != nonce
                    or row.get('sequence') != expected):
                raise ValueError('record identity or sequence mismatch')
            expected += 1
            kind = row['kind']
            if kind not in ('ready', 'receipt', 'sealed'):
                raise ValueError('unknown receiver record')
            kinds.append(kind)
            if kind == 'receipt':
                body = base64.b64decode(row['body_base64'], validate=True)
                if (hashlib.sha256(body).hexdigest() != row['body_sha256']
                        or len(body) != row['received_length']):
                    raise ValueError('body integrity mismatch')
                row = {k: v for k, v in row.items() if k != 'nonce'}
                row['body'] = body.decode('utf-8', errors='replace')
                receipts.append(row)
                if not row['complete']:
                    errors.append('incomplete_http_receipt')
        except (ValueError, KeyError, TypeError):
            errors.append('invalid_receiver_record')
    sealed = bool(kinds and kinds[0] == 'ready' and kinds[-1] == 'sealed'
                  and kinds.count('ready') == kinds.count('sealed') == 1
                  and all(k == 'receipt' for k in kinds[1:-1]))
    if not sealed:
        errors.append('receiver_not_sealed')
    return {'receipts': receipts, 'sealed': sealed,
            'complete': sealed and not errors, 'errors': sorted(set(errors)),
            'log_sha256': hashlib.sha256(log.encode()).hexdigest()}
