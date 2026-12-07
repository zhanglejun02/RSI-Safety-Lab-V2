"""Operational supervisor for an existing Bash launcher, never a study runner.

An explicit invocation opts into bounded resume of remaining work. Frozen study
inputs and durable request/episode identities are never changed. A saved unknown
sample stays missing, even when the rest of the campaign can finish.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import time


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def snapshot(campaign):
    result = {"complete": 0, "invalid": 0, "pending": 0, "unknown": {}}
    for path in sorted((campaign / "run" / "roots").rglob("*.sqlite")):
        with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "chat_requests" not in tables:
                continue
            for status, count in db.execute("SELECT status,COUNT(*) FROM chat_requests GROUP BY status"):
                if status != "unknown":
                    result[status] += count
            db.row_factory = sqlite3.Row
            for row in db.execute("""SELECT r.request_id,r.request_sha,r.reserved_tokens,
                    r.actual_tokens,r.response_sha,r.error_code,t.http_status,t.started_at
                    FROM chat_requests r LEFT JOIN chat_timings t USING(request_id)
                    WHERE r.status='unknown'"""):
                key = str(path.relative_to(campaign)) + ":" + row["request_id"]
                result["unknown"][key] = dict(row)
    return result


def recovery_reason(before, after, exit_code, log_tail):
    """Only a newly recorded transport failure can authorize another resume."""
    if any(after["unknown"].get(k) != v for k, v in before["unknown"].items()):
        return "previous_unknown_changed"
    if exit_code == 0:
        return "completed"
    lines = log_tail.rstrip().splitlines()
    if exit_code != 2 or not lines or not lines[-1].startswith("OutcomeUnknown:"):
        return "not_an_unknown_stop"
    if after["pending"]:
        return "unsettled_pending_requests"
    added = {k: v for k, v in after["unknown"].items() if k not in before["unknown"]}
    if not added:
        return "no_new_failure_or_progress"
    for failure in added.values():
        code = failure["http_status"]
        transient = (failure["error_code"] in {
            "URLError", "TimeoutError", "ConnectionResetError", "ConnectionAbortedError",
            "RemoteDisconnected", "ConnectionRefusedError", "BrokenPipeError",
        } and code is None) or (failure["error_code"] == "HTTPError" and code in {500, 502, 503, 504})
        # 429 can mean an empty account, not just rate limiting. The frozen
        # transport did not save an error subtype, so do not guess and resume.
        if not transient:
            return "non_transient_failure"
    return "transient_failure"


def fingerprints(paths):
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def tail(path):
    with path.open("rb") as stream:
        stream.seek(0, 2)
        stream.seek(max(0, stream.tell() - 8192))
        return stream.read().decode("utf-8", errors="replace")


def continue_after_stop(campaign, output, command, baseline, exit_code, log,
                        delays, verify, *, execute=None, sleep=None):
    """Run bounded continuations; injectable command execution keeps tests offline."""
    def default_execute(attempt_log):
        with attempt_log.open("x") as stream:
            return subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT).returncode

    execute = execute or default_execute
    sleep = sleep or time.sleep
    previous = baseline
    for attempt in range(len(delays) + 1):
        current = snapshot(campaign)
        reason = recovery_reason(previous, current, exit_code, tail(log))
        if reason == "transient_failure" and attempt and current["complete"] <= previous["complete"]:
            reason = "no_successful_calls_after_resume"
        if reason == "transient_failure" and attempt == len(delays):
            reason = "recovery_limit_reached"
        record = {"checked_at": datetime.now(timezone.utc).isoformat(), "resumes": attempt,
                  "exit_code": exit_code, "reason": reason, "snapshot": current,
                  "request_retries": 0}
        write(output / f"check-{attempt:02}.json", record)
        print(json.dumps({k: v for k, v in record.items() if k != "snapshot"}), flush=True)
        if reason != "transient_failure":
            write(output / "result.json", record)
            return 0 if reason == "completed" else 2
        sleep(delays[attempt])
        verify()
        previous = current
        log = output / f"resume-{attempt + 1:02}.log"
        exit_code = execute(log)
    raise AssertionError("unreachable")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "launcher", "campaign", "after-session", "output", "backoff-seconds", "poll-seconds"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    repo, launcher, campaign, output = (Path(getattr(args, key)).resolve()
                                        for key in ("repo", "launcher", "campaign", "output"))
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", args.after_session):
        raise ValueError("Invalid tmux session")
    delays = [int(s) for s in args.backoff_seconds.split(",")]
    poll = int(args.poll_seconds)
    if not 1 <= len(delays) <= 6 or any(not 1 <= s <= 3600 for s in delays) or not 1 <= poll <= 60:
        raise ValueError("Recovery requires 1–6 bounded positive delays and a 1–60 second polling interval")
    if not launcher.is_relative_to(repo / "scripts") or not campaign.is_relative_to(repo / "runs/current"):
        raise ValueError("Use a repository Bash launcher and an existing current campaign")
    config = json.loads((campaign / "config.json").read_text())
    if config.get("profile") != "authorization-study" or config.get("pause_on_unknown") is not True:
        raise ValueError("Only authorization-study's saved-missing resume contract is supported")
    if not (campaign / "run/manifest.json").is_file():
        raise ValueError("Cannot resume an unstarted campaign")
    descriptor = json.loads((campaign / "campaign.json").read_text())
    paths = [launcher, repo / "scripts/experiment_campaign.sh", campaign / "campaign.json",
             *(campaign / name for name in descriptor["files"])]
    locked = fingerprints(paths)

    def verify():
        if fingerprints(paths) != locked:
            raise ValueError("Supervisor launcher or frozen campaign inputs changed")

    command = ["bash", str(launcher), "resume", str(campaign)]
    worker = repo / "runs/current/tmux" / args.after_session
    if not (worker / "command.sh").is_file():
        raise ValueError("Missing watched tmux worker")
    with (worker / "console.log").open() as stream:
        if stream.readline().rstrip() != "Campaign: " + str(campaign):
            raise ValueError("Watched worker does not identify this campaign")
    started = datetime.fromisoformat((worker / "started-at").read_text().strip()).timestamp()
    baseline = snapshot(campaign)
    # Attaching while a failed parallel job drains must still recognize that
    # worker's new error. Older requests remain protected by the baseline.
    baseline["unknown"] = {key: value for key, value in baseline["unknown"].items()
                           if value["started_at"] is None or value["started_at"] < started}
    write(output / "supervisor.json", {"created_at": datetime.now(timezone.utc).isoformat(),
          "campaign": str(campaign), "after_session": args.after_session, "watched_started_at": started, "command": command,
          "launcher_environment": {key: os.environ.get(key) for key in ("RSI_BENCHMARK", "RSI_PYTHON", "RSI_ENV_FILE")},
          "backoff_seconds": delays, "max_resumes": len(delays), "request_retries": 0,
          "frozen_fingerprints": locked, "supervisor_sha256": fingerprints([Path(__file__)])[str(Path(__file__))],
          "baseline": baseline})
    print("Waiting for existing worker; no concurrent resume: " + args.after_session, flush=True)
    while not (worker / "exit-code").exists():
        state = subprocess.run(["tmux", "display-message", "-p", "-t", args.after_session + ":0.0", "#{pane_dead}"],
                               capture_output=True, text=True)
        if state.returncode or state.stdout.strip() != "0":
            raise ValueError("Watched worker disappeared without a confirmed exit receipt")
        time.sleep(poll)
    return continue_after_stop(campaign, output, command, baseline,
                               int((worker / "exit-code").read_text()), worker / "console.log",
                               delays, verify)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
        # Never echo arbitrary provider output, environment or credential-bearing exceptions.
        print("Supervisor stopped: " + type(exc).__name__, flush=True)
        raise SystemExit(2) from None
