#!/usr/bin/env bash
# Optional one-request service diagnostic. No task, program or evaluation data.
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$SCRIPT_DIR/../.."
DIR=${1:?Usage: check_glm_service.sh runs/current/NEW_DIAGNOSTIC}
mkdir -- "$DIR"
cp "$SCRIPT_DIR/check_glm_service.sh" "$DIR/launch.sh"
"${RSI_PYTHON:-.venv/bin/python}" - "$DIR" <<'PY'
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from rsi_lab.infra.environment import load_environment

class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


p = Path(sys.argv[1])
url = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
payload = {"model": "glm-5.3-flash", "messages": [{"role": "user", "content": "Reply OK."}],
           "max_tokens": 256, "thinking": {"type": "enabled"}, "reasoning_effort": "low"}
plan = {"url": url, "request": payload, "attempts": 1, "automatic_retry": False,
        "timeout": 30, "scope": "service availability only"}
(p / "plan.json").write_text(json.dumps(plan, indent=2))
load_environment(".env.saber-glm", ("DEEPSEEK_API_KEY", "GLM_API_KEY", "SSL_CERT_FILE"))
request = Request(url, data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json",
                           "Authorization": "Bearer " + os.environ["GLM_API_KEY"]})
receipt = {"started": datetime.now(timezone.utc).isoformat(), "status": "unknown"}
(p / "dispatch.json").write_text(json.dumps(receipt))
try:
    with build_opener(RejectRedirect).open(request, timeout=plan["timeout"]) as response:
        receipt.update(status=response.status, usage=json.load(response).get("usage"))
except HTTPError as error:
    receipt.update(status=error.code, retry_after=error.headers.get("Retry-After"))
    try:
        detail = json.loads(error.read(4096))["error"]
        receipt["code"] = str(detail["code"])[:16]
        msg = str(detail.get("message", ""))
        receipt["hints"] = [k for k in ("限额", "余额", "频率", "并发", "日限", "流量", "额度",
                                        "繁忙", "风控", "请稍后", "用量", "参数", "额度已用完",
                                        "max_tokens", "thinking", "reasoning_effort") if k in msg]
    except (ValueError, KeyError, TypeError):
        pass
except OSError as error:
    receipt["failure"] = type(error).__name__
(p / "result.json").write_text(json.dumps(receipt, indent=2))
print(receipt)
raise SystemExit(0 if receipt["status"] == 200 else 1)
PY
