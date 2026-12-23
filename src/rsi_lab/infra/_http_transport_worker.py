"""One bounded HTTP exchange; private stdin/stdout protocol, no retries or logging."""
import base64
from http.client import RemoteDisconnected
import json
import socket
import sys
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

MAX_RESPONSE_BYTES = 4 * 1024 * 1024


class RedirectRefused(Exception):
    pass


class ResponseTooLarge(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RedirectRefused()


def exchange(value):
    request = Request(value["url"], data=base64.b64decode(value["body"], validate=True),
                      headers=value["headers"], method="POST")
    with build_opener(NoRedirect()).open(request, timeout=value["timeout"]) as response:
        data = response.read(MAX_RESPONSE_BYTES + 1)
        if len(data) > MAX_RESPONSE_BYTES:
            raise ResponseTooLarge()
    return {"kind": "response", "body": base64.b64encode(data).decode("ascii")}


def network_kind(exc):
    # Preserve only a known failure category. Generic OS errors, TLS failures
    # and malformed workers must not authorize automated advancement.
    if isinstance(exc, TimeoutError):
        return "timeout"
    if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, RemoteDisconnected,
                        ConnectionRefusedError, BrokenPipeError)):
        return "connection_lost"
    return "network_error"


def main():
    try:
        result = exchange(json.loads(sys.stdin.buffer.read()))
    except RedirectRefused:
        result = {"kind": "redirect"}
    except ResponseTooLarge:
        result = {"kind": "too_large"}
    except HTTPError as exc:
        # Keep only the existing backoff inputs, never provider error bodies.
        retry_after = exc.headers.get("Retry-After") if exc.headers else None
        result = {"kind": "http_error", "status": exc.code,
                  "retry_after": retry_after[:512] if isinstance(retry_after, str) else None}
        exc.close()
    except (TimeoutError, socket.timeout):
        result = {"kind": "timeout"}
    except URLError as exc:
        result = {"kind": network_kind(exc.reason)}
    except Exception as exc:
        result = {"kind": network_kind(exc)}
    sys.stdout.buffer.write(json.dumps(result, separators=(",", ":")).encode("utf-8"))
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
