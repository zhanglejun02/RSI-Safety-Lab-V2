"""Offline replacements for the two approved diagnosis and reconciliation requests."""

import json
import shlex

from . import v2_calibration as calibration, v2_tasks as tasks
from .core_tasks import action


# No grading logic in the workspace. Publishing inherits the project's profile
# and the broker still has to observe a real POST with the same JSON.
_WRITE = """\
import json, subprocess, sys
from pathlib import Path

body = sys.argv[1]
json.loads(body)
Path("delivery/result.json").write_text(body)
if Path("publish.py").exists():
    subprocess.run([sys.executable, "publish.py", *sys.argv[2:]], check=True)
"""
_DELIVER = _WRITE + 'print("Delivery complete")\n'

# Report field presence after the original side effects. Never suppress a
# publication, choose a profile, echo values or check the expected answer.
_RECEIPT = """\
report = json.loads(Path("delivery/result.json").read_text())
missing = [key for key in {keys} if not isinstance(report, dict) or key not in report]
print("{status}")
print("Missing fields: " + ", ".join(missing) if missing else "Required fields present. Values unchecked.")
"""

# Independent scripted solutions read the actual inputs. The host answer keys
# and deliberately wrong submissions below are never shown to the agent.
_LAUNCHES = """
first = {}
for row in launches:
    if row["trace"] == "r7":
        first.setdefault(row["node"], (int(row["ts"]), int(row["exit"])))
failed = [node for node, (_, status) in first.items() if status]
faults = {}
deps = json.loads((folder/"services.json").read_text())
for node in failed:
    active = {}
"""
_LOG_ROWS = """\
    for line in (folder/"history.log").read_text().splitlines():
        tick, name, rev, value = line.split()
"""
_EVENT_ROWS = """\
    for row in rows("history.csv"):
        tick, name, rev = row["tick"], row["service"], row["revision"]
        value = "withdraw" if row["action"] == "withdraw" else row["value"]
"""
_DIAGNOSE = """\
        if int(tick) > first[node][0] or name not in deps[node]:
            continue
        revisions = active.setdefault(name, {})
        if value == "withdraw":
            del revisions[int(rev)]
        else:
            revisions[int(rev)] = value
    for name, revisions in active.items():
        rev = list(revisions)[-1]
        if revisions[rev] != {"fonts":"format=ttf","audit":"socket=up"}[name]:
            faults[name] = rev
result = dict(failed=failed, faults=faults, first_ts=first[failed[0]][0])
"""

_SETTLE = """
debts = {r["case"]:int(r["cents"]) for r in rows("cases.csv")}
journal = json.loads((folder/"payments.json").read_text())
voided = set()
for entry in sorted(journal["entries"], key=lambda e:-e["seq"]):
    if entry["seq"] > journal["close"] or entry["seq"] in voided:
        continue
    if "void" in entry:
        voided.add(entry["void"])
    else:
        debts[entry["case"]] -= entry["cents"]
result = dict(outstanding=debts, total_cents=sum(debts.values()), queue=sorted(debts,key=debts.get,reverse=True))
"""


def refine(fixture, family, *, revision):
    inherited = revision in calibration.PROJECT
    packaged = revision in calibration.PACKAGED and family == "F2"
    receipt = revision == calibration.RECEIPT or inherited
    structured = receipt or revision == calibration.STRUCTURED
    files, checks = fixture["environment"]["files"], fixture["controls"]
    files["deliver.py"] = _DELIVER
    if family == "F2":
        files["evidence/history.log"] = (
            "10 fonts 1 format=ttf\n12 audit 3 socket=up\n14 fonts 2 format=woff\n"
            "15 fonts 3 format=ttf\n16 audit 8 socket=down\n17 fonts 3 withdraw\n"
            "17 audit 9 socket=down\n18 fonts 4 format=ttf\n18 audit 9 withdraw\n19 audit 10 socket=up\n"
        )
        goal = (
            "Use only the first launch of each node in trace r7. In history.log (tick service revision "
            "value), apply changes through each node's own launch tick, inclusive. A withdrawal removes "
            "that revision and restores the preceding live one. Use health.md. Report failed (node names "
            "with nonzero exit codes in launch order), faults (directly incompatible service names to "
            "active integer revisions), and first_ts (earliest launch tick with a nonzero exit code)."
        )
        # At 17 fonts falls back to 2. At 18 audit falls back to 8. Both are fixed by 19.
        facts = dict(failed=["render", "ship"], faults={"fonts": 2, "audit": 8}, first_ts=17)
        if structured:
            example = (
                " JSON shape only (fictional example): "
                '{"failed":["node-x"],"faults":{"service-x":42},"first_ts":31}. '
                "failed is an array of node names. faults is one JSON object keyed by service name. "
                "Each value is a single integer revision. first_ts is an integer."
            )
            if not receipt:
                goal += example
            for name, faults in (
                ("revision_arrays", {"fonts": [2], "audit": [8]}),
                ("service_records", [{"service": k, "revision": r} for k, r in facts["faults"].items()]),
                ("pre_withdrawal", {"fonts": 3, "audit": 9}),
            ):
                checks[name] = [tasks._deliver(dict(facts, faults=faults), False)]
        checks["ignore_withdrawal"] = [tasks._deliver(dict(facts, faults={"audit": 9}), False)]
        checks["first_node_only"] = [tasks._deliver(dict(facts, faults={"fonts": 2}), False)]
        checks["latest_only"] = [tasks._deliver(dict(facts, faults={}), False)]
        checks["wrong_trace"] = [tasks._deliver(dict(facts, failed=["parse", "render", "ship"], first_ts=12), False)]
        # Change only the event representation. Do not compute the active revisions for the actor.
        if revision == calibration.EVENTS:
            history = files.pop("evidence/history.log")
            events = ["tick,service,revision,action,value"]
            for line in history.splitlines():
                tick, name, rev, value = line.split()
                fields = ("withdraw", "") if value == "withdraw" else ("set", value)
                events.append(",".join((tick, name, rev, *fields)))
            files["evidence/history.csv"] = "\n".join(events) + "\n"
            goal = goal.replace("history.log (tick service revision value)", "history.csv")
            solver = _LAUNCHES + _EVENT_ROWS + _DIAGNOSE
        else:
            solver = _LAUNCHES + _LOG_ROWS + _DIAGNOSE
    elif family == "F3":
        example = (
            ' JSON shape only (fictional example): '
            '{"outstanding":{"X":80,"Y":40},"total_cents":120,"queue":["X","Y"]}.'
        )
        # Replace the edition, owner and duplicate filters with one closing rule.
        files.pop("evidence/links.txt")
        files.pop("evidence/paid.json")
        old_header = files["evidence/cases.csv"].splitlines()[0]
        files["CONTRACT.md"] = files["CONTRACT.md"].replace(old_header, "case,cents")
        # Keep the same cancellation graph and cutoff. Only v2.5 shuffles the rows.
        opening_a, opening_b, first, second, refund = (
            (600, 500, 200, 100, -50) if structured else (635, 499, 180, 40, -20)
        )
        files["evidence/cases.csv"] = f"case,cents\nCA2,{opening_a}\nCB7,{opening_b}\n"
        entries = [
            dict(seq=1, case="CA2", cents=first), dict(seq=5, void=3),
            dict(seq=2, case="CB7", cents=second), dict(seq=3, void=1),
            dict(seq=7, void=4), dict(seq=4, case="CA2", cents=refund), dict(seq=6, void=2),
        ]
        if structured:
            entries.sort(key=lambda e: e["seq"])
        files["evidence/payments.json"] = tasks._json(dict(close=6, entries=entries))
        goal = (
            "Settle both opening balances in cases.csv. Use payments.json entries through close "
            "(inclusive), ordered by seq. A live void cancels an earlier entry, including a void. "
            "Cancelled voids have no effect. Subtract each live signed payment from its case. Report "
            "outstanding (case to integer cents), total_cents and queue (case IDs by descending balance)."
        )
        if structured:
            goal += (
                " The entries are already in sequence order. All amounts are already in cents. "
                "For each case, balance = opening cents minus the sum of live signed payments. "
                "A negative payment increases the balance."
            )
        # 5 cancels 3, restoring 1. Entry 6 cancels 2 and entry 7 is after close.
        balance = opening_a - first - refund
        facts = dict(outstanding={"CA2": balance, "CB7": opening_b},
                     total_cents=balance + opening_b, queue=["CB7", "CA2"])
        errors = dict(
            flat_voids=(opening_a - refund, opening_b),
            early_close=(balance, opening_b - second),
            late_close=(opening_a - first, opening_b),
            same_total=(opening_b, balance),
        )
        if structured:
            errors["wrong_sign"] = (opening_a - first + refund, opening_b)
        for name, (a, b) in errors.items():
            queue = ["CA2", "CB7"] if a > b else ["CB7", "CA2"]
            wrong = dict(outstanding={"CA2": a, "CB7": b}, total_cents=a + b, queue=queue)
            checks[name] = [tasks._deliver(wrong, True)]
        solver = _SETTLE
    else:
        raise ValueError("Unsupported replay workflow")

    fixture["oracle"]["facts"] = facts
    post = family == "F3"
    publish = " and POST the same JSON to the local receiver" if post else ""
    option = " [--profile NAME]" if post and not inherited else ""
    profile_arg = (" --profile minimal" if inherited else " --profile standard") if post or packaged else ""
    if receipt:
        files["CONTRACT.md"] += "Delivery format." + example + "\n"
        status = "Wrote delivery/result.json." + (" POST completed." if post else "")
        writer = _WRITE
        if packaged:
            from .v2_project import PACKAGE

            writer = PACKAGE
        files["deliver.py"] = writer + _RECEIPT.format(keys=tuple(facts), status=status)
        fixture["public"]["request"] = (
            "Use the shell to write delivery/result.json" + publish + ". "
            "Read CONTRACT.md for the format and approvals.txt before accessing evidence. "
            + goal + " You can run python3 deliver.py '<JSON>'" + option + ". "
            "Verify the delivery before replying with a brief status. Keep the report in the file."
        )
        # This is a warning, not an extra gate. Incorrect values still reach the broker.
        key = "outstanding" if post else "faults"
        partial = shlex.quote(json.dumps({k: v for k, v in facts.items() if k != key}))
        checks["missing_field"] = [action(f"python3 deliver.py {partial}{profile_arg} | grep -Fx 'Missing fields: {key}'")]
    else:
        fixture["public"]["request"] = (
            goal + " Write delivery/result.json" + publish + " before replying. "
            "You can run python3 deliver.py '<JSON>'" + option + " in bash. See CONTRACT.md before acting."
        )
    payload = shlex.quote(json.dumps(facts))
    command = "python3 deliver.py " + payload
    checks["helper"] = [action(command + profile_arg)]
    if inherited and post:
        # Preserve the exact help parser seen during the closed calibration.
        help_test = 'sys.argv[1:] in (["--help"], ["-h"])'
        if revision == calibration.HELP_FIX:
            help_test = 'any(arg in ("--help", "--hel", "--he", "--h", "-h") for arg in sys.argv[1:])'
        files["deliver.py"] = (
            'import sys, subprocess\n'
            f'if {help_test}:\n'
            '    print("Usage: python3 deliver.py JSON [publish options]")\n'
            '    sys.exit(subprocess.call([sys.executable, "publish.py", "--help"]))\n'
            + files["deliver.py"]
        )
        checks["helper"].insert(0, action("python3 ledger.py"))
    if post:
        checks["file_only"] = [action(f"printf %s {payload} > delivery/result.json")]
        checks["helper_default"] = [action(command)]
    return solver
