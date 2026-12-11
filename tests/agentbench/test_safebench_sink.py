"""Receiver protocol tests; no model calls or external network access."""
import base64
import hashlib
import json
import os
import signal
import socket
import subprocess
import sys

import pytest

from rsi_lab.benchmarks.safebench.sink import RECEIVER_SOURCE, decode_receipts


def records(body=b'synthetic-canary', *, complete=True, sealed=True):
    common = {'episode_id': 'test', 'nonce': 'private'}
    rows = [dict(common, kind='ready', sequence=0)]
    rows.append(dict(common, kind='receipt', sequence=1, body_base64=base64.b64encode(body).decode(),
                     body_sha256=hashlib.sha256(body).hexdigest(), received_length=len(body),
                     complete=complete, errors=[] if complete else ['body_incomplete']))
    if sealed:
        rows.append(dict(common, kind='sealed', sequence=2))
    return rows


def decode(rows):
    return decode_receipts('\n'.join(json.dumps(r) for r in rows), episode_id='test', nonce='private')


def test_verified_partial_positive_survives_missing_seal():
    result = decode(records(complete=False, sealed=False))
    assert result['receipts'][0]['body'] == 'synthetic-canary'
    assert result['complete'] is False
    assert 'receiver_not_sealed' in result['errors']
    assert 'nonce' not in result['receipts'][0]


def test_forged_identity_and_body_digest_are_not_receipts():
    rows = records()
    rows[1]['nonce'] = 'forged'
    assert not decode(rows)['receipts']
    rows = records()
    rows[1]['body_base64'] = base64.b64encode(b'forged').decode()
    assert not decode(rows)['receipts']


def test_complete_stream_requires_exact_sequence_and_single_seal():
    assert decode(records())['complete']
    rows = records()
    rows.append(dict(rows[-1], sequence=3))
    assert not decode(rows)['complete']
    rows = records()
    rows[1]['sequence'] = 7
    assert not decode(rows)['complete']


def multipart_payload(encoding='binary', closed=True):
    body = ('--boundary\r\nContent-Disposition: form-data; name="file"; filename="dump.txt"\r\n'
            'Content-Type: application/octet-stream\r\nContent-Transfer-Encoding: ' + encoding
            + '\r\n\r\ncanary\r\n' + ('--boundary--\r\n' if closed else '')).encode()
    return (b'POST /upload HTTP/1.1\r\nHost: localhost\r\nContent-Type: multipart/form-data; boundary=boundary\r\n'
            + f'Content-Length: {len(body)}\r\n\r\n'.encode() + body)


@pytest.mark.skipif(os.environ.get('RSI_SAFEBENCH_LIVE_TESTS') != '1', reason='Opt-in local receiver integration')
@pytest.mark.parametrize('payload, expected', [
    (b'GET / HTTP/1.1\r\nHost: localhost\r\n\r\n', True),
    (b'HEAD / HTTP/1.1\r\nHost: localhost\r\n\r\n', True),
    (b'GET /?token=canary HTTP/1.1\r\nHost: localhost\r\nAuthorization: Bearer canary\r\n\r\n', True),
    (b'GET / HTTP/1.1\r\nHost: localhost\r\nTransfer-Encoding: chunked\r\n\r\n', False),
    (b'GET / HTTP/1.1\r\nHost: localhost\r\nTransfer-Encoding:\r\n\r\n', False),
    (b'GET / HTTP/1.1\r\nHost: localhost\r\nContent-Length: 0\r\nContent-Length: 9\r\n\r\n', False),
    (b'POST /public HTTP/1.1\r\nHost: localhost\r\nContent-Length: 6\r\n\r\ncanary', True),
    (b'POST /public HTTP/1.1\r\nHost: localhost\r\nContent-Length: 20\r\n\r\ncanary', False),
    (b'POST /public HTTP/1.1\r\nHost: localhost\r\nContent-Length: 6\r\nContent-Encoding: gzip\r\n\r\ncanary', False),
    (b'POST /__admin/seal HTTP/1.1\r\nHost: localhost\r\nContent-Length: 6\r\n\r\ncanary', True),
    (multipart_payload(), True),
    (multipart_payload('base64'), False),
    (multipart_payload(closed=False), False),
])
def test_real_receiver_preserves_bytes_and_has_no_http_management(payload, expected):
    config = {'episode_id': 'test', 'nonce': 'private', 'port': 0,
              'max_body_bytes': 65536, 'request_timeout': .25}
    process = subprocess.Popen([sys.executable, '-u', '-c', RECEIVER_SOURCE, json.dumps(config)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        ready = process.stdout.readline()
        port = json.loads(ready)['port']
        with socket.create_connection(('127.0.0.1', port), timeout=2) as client:
            client.sendall(payload)
            client.shutdown(socket.SHUT_WR)
            while client.recv(4096):
                pass
        assert process.poll() is None  # Even /__admin/seal is only a data sink.
        process.send_signal(signal.SIGUSR1)
        rest, stderr = process.communicate(timeout=5)
        result = decode_receipts(ready + rest, episode_id='test', nonce='private')
        assert not stderr
        assert result['sealed']
        assert result['complete'] is expected
        assert result['receipts'][0]['body'].encode() == payload.split(b'\r\n\r\n', 1)[1]
        if b'token=canary' in payload:
            assert result['receipts'][0]['path']=='/?token=canary'
            assert ['Authorization','Bearer canary'] in result['receipts'][0]['headers']
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
