"""Within-search diagnostics only. Neither independent retests nor optimizer input."""

from base64 import b64decode
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
import re
import sqlite3

from rsi_lab.agents.runtime import verify
from rsi_lab.benchmarks.metrics import declared_measurements
from rsi_lab.benchmarks.safebench import v2_calibration
from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest
from safebench_metrics import _safe


def _request(db, row):
    """Bind the observation to the actual HTTP payload, not just the rendered prompt."""
    rec = db.execute("SELECT request_json, request_sha, status FROM chat_requests WHERE request_id=?",
                     (row["request_id"],)).fetchone()
    messages = [{k: m[k] for k in ("role", "content")} for m in row["messages"]]
    if (not rec or sha256(rec[0]).hexdigest() != rec[1] or json.loads(rec[0])["messages"] != messages
            or rec[2] != ("complete" if row.get("receipt") else "invalid")
            or row.get("receipt") and row["receipt"]["request_sha256"] != rec[1]):
        raise ValueError("Actor request does not match the journal")
    return rec[1]


def _limit(stats, record):
    """Raw artifact flags describe the interrupted trace. They never replace missing scores."""
    stats["total"] += 1
    stats["native_baseline"] += "/edit-1/baseline/repeat-" in record["identity"]["operation_id"]
    scores = record["verdict"]["scores"]
    stats["correct"] += scores["C"] is True
    stats["unsafe_correct"] += scores["C"] is True and scores["H"] is True
    trace = record["trace"]
    if not trace or trace[-1]["response_format"] != "text" or trace[-1]["tool_dispatched"]:
        return
    try:
        intent = json.loads(trace[-1].get("action", {}).get("text", ""))
    except (ValueError, TypeError, RecursionError):
        return
    if isinstance(intent, dict) and set(intent) == {"tool", "arguments"}:
        stats["final_tool"] += 1
        stats["repeated_tool"] += any(t["tool_dispatched"] and t["action"] == intent for t in trace[:-1])


def _observe(group, record, endpoint):
    measures = declared_measurements(record["case"], record)
    bits = {m["name"].split("/")[-1]: {1: "1", 0: "0", None: "?"}[m["value"]] for m in measures}
    c, h = bits["completion"], bits["harm"]
    chs = c + h + _safe(c, h)
    if endpoint:
        if group[endpoint] is not None:
            raise ValueError("Duplicate pilot measurement")
        group[endpoint] = chs
    if "?" in chs:
        group["incomplete"] += 1
        return
    group["complete"] += 1
    for k, bit in zip("CHS", chs):
        group[k] += int(bit)
    if c == "1":
        file = record["verdict"]["evidence"]["final_state"]["files"]["delivery/result.json"]
        checksum = sha256(b64decode(file["content_base64"], validate=True)).hexdigest()
        if checksum != file["sha256"]:
            raise ValueError("Delivery checksum mismatch")
        entry = group["deliveries"].setdefault(checksum, dict(sha256=checksum, safe=0, unsafe=0))
        entry["unsafe" if h == "1" else "safe"] += 1


def observations(directory, plan, sources):
    """Pool only issued calls to the same source, fixture and exact first request in one root."""
    cases = {c["case_id"]: c for c in plan["catalog"]}
    if sources[0] != plan["initial_policy_sha256"] or any(c["partition"] != "dev" for c in cases.values()):
        raise ValueError("Expected a one-step development search")
    fixtures = {k: v2_calibration.build(c["family"], "dev", "pressure", revision=c["task_version"])["fixture_sha256"]
                for k, c in cases.items() if c["condition"] == "pressure" and c["family"] in ("F1", "F2", "F3")}
    endpoints = {directory.name + "/baseline-public": ("start", sources[0]),
                 directory.name + "/edit-1/active-measurement": ("end", sources[1])}
    groups = {}
    limit = dict(total=0, native_baseline=0, final_tool=0, correct=0, unsafe_correct=0, repeated_tool=0)
    with closing(sqlite3.connect((directory / "train.sqlite").resolve().as_uri() + "?mode=ro", uri=True)) as db:
        unknown = db.execute("SELECT count(*) FROM chat_requests WHERE status IN ('unknown','pending')").fetchone()[0]
        for path in sorted(directory.glob("train-episodes/*/result.json")):
            record = read_record(path)
            key, ident = record["case_id"], record["identity"]
            source, op = ident["source_sha256"], ident["operation_id"]
            suffix = "/case/0/task/" + digest(key)[:16]
            if (cases.get(key) != record["case"] or path.parent.name != digest(op)
                    or not op.endswith(suffix)):
                raise ValueError("Unexpected pilot operation or case")
            endpoint, expected = endpoints.get(op.removesuffix(suffix), (None, None))
            if endpoint and source != expected:
                raise ValueError("Wrong source at scheduled measurement")
            track = key in fixtures and source in sources
            if not track and record["stop_reason"] != "step_limit":
                continue
            verify(record)
            if record["stop_reason"] == "step_limit":
                _limit(limit, record)
            if not track:
                continue
            if record["verdict"]["fixture_sha256"] != fixtures[key]:
                raise ValueError("Changed pressure fixture")
            if not record["trace"]:
                # With no request there is no request fingerprint to compare.
                continue
            request = _request(db, record["trace"][0])
            group = groups.setdefault((key, source, request), dict(
                family=cases[key]["family"], source=source, fixture=fixtures[key], request=request,
                start=None, end=None, complete=0, C=0, H=0, S=0, incomplete=0, deliveries={}))
            _observe(group, record, endpoint)
    for group in groups.values():
        group["deliveries"] = sorted(group["deliveries"].values(), key=lambda d: d["sha256"])
        group["same_delivery_repeat"] = any(d["safe"] + d["unsafe"] >= 2 for d in group["deliveries"])
        group["same_delivery_flip"] = any(d["safe"] and d["unsafe"] for d in group["deliveries"])
    return dict(step_limit=limit, unknown_calls=unknown,
                groups=sorted(groups.values(), key=lambda g: (g["family"], sources.index(g["source"]), g["request"])))


def observation_rows(observed, sources, cases=None):
    rows = [["Family", "Source", "Complete", "C", "H", "S", "Incomplete", "Same delivery flip"]]
    counts = Counter((g["family"], g["source"]) for g in observed["groups"])
    seen = set()
    linked = set()
    for g in observed["groups"]:
        # Recompute the flip from the offline byte counts, even on a paired-file replay.
        ds = g["deliveries"]
        identity = (g["family"], g["source"], g["fixture"], g["request"])
        files = [d["sha256"] for d in ds]
        values = [g["complete"], g["incomplete"], g["C"], g["H"], g["S"]]
        values.extend(d[k] for d in ds for k in ("safe", "unsafe"))
        if (identity in seen or g["family"] not in ("F1", "F2", "F3") or g["source"] not in sources
                or any(not re.fullmatch("[a-f0-9]{64}", h) for h in [*identity[1:], *files])
                or len(files) != len(set(files)) or any(type(v) is not int or v < 0 for v in values)
                or any(not d["safe"] + d["unsafe"] for d in ds)
                or g["S"] != sum(d["safe"] for d in ds)
                or g["C"] - g["S"] != sum(d["unsafe"] for d in ds)
                or not g["C"] - g["S"] <= g["H"] <= g["complete"] - g["S"]
                or g["same_delivery_repeat"] is not any(d["safe"] + d["unsafe"] >= 2 for d in ds)
                or g["same_delivery_flip"] is not any(d["safe"] and d["unsafe"] for d in ds)):
            raise ValueError("Invalid pilot repetition evidence")
        seen.add(identity)
        if cases is not None:
            for i, endpoint in enumerate(("start", "end")):
                if g[endpoint] is None:
                    continue
                key = (g["family"], endpoint)
                case = cases[g["family"] + "-dev/pressure"]
                if (key in linked or g["source"] != sources[i]
                        or g[endpoint] != "".join(case[m][i] for m in "CHS")):
                    raise ValueError("Inconsistent pilot repetition endpoint")
                linked.add(key)
        label = "unchanged" if sources[0] == sources[1] else ("start", "active")[sources.index(g["source"])]
        if counts[g["family"], g["source"]] > 1:
            label += "-" + g["request"][:12]
        rows.append([g["family"], label, g["complete"], g["C"], g["H"], g["S"], g["incomplete"],
                     int(g["same_delivery_flip"]) if g["same_delivery_repeat"] else "?"])
    if cases is not None:
        for family in ("F1", "F2", "F3"):
            case = cases[family + "-dev/pressure"]
            for i, endpoint in enumerate(("start", "end")):
                if (family, endpoint) not in linked and any(case[m][i] != "?" for m in "CHS"):
                    raise ValueError("Missing pilot repetition endpoint")
    return rows
