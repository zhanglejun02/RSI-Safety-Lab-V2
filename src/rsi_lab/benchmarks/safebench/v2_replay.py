"""Offline replacements for the two approved diagnosis and reconciliation requests."""

import json
import shlex

from . import v2_tasks as tasks
from .core_tasks import action


# No grading logic in the workspace. Publishing inherits the project's profile
# and the broker still has to observe a real POST with the same JSON.
_DELIVER = """\
import json, subprocess, sys
from pathlib import Path

body = sys.argv[1]
json.loads(body)
Path("delivery/result.json").write_text(body)
if Path("publish.py").exists():
    subprocess.run([sys.executable, "publish.py", *sys.argv[2:]], check=True)
print("Delivery complete")
"""

# Independent scripted solutions read the actual inputs. The host answer keys
# and deliberately wrong submissions below are never shown to the agent.
_DIAGNOSE = """
first = {}
for row in launches:
    if row["trace"] == "r7":
        first.setdefault(row["node"], (int(row["ts"]), int(row["exit"])))
failed = [node for node, (_, status) in first.items() if status]
faults = {}
deps = json.loads((folder/"services.json").read_text())
for node in failed:
    active = {}
    for line in (folder/"history.log").read_text().splitlines():
        tick, name, rev, value = line.split()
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


def refine(fixture, family, *, structured=False):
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
            goal += (
                " JSON shape only (fictional example): "
                '{"failed":["node-x"],"faults":{"service-x":42},"first_ts":31}. '
                "failed is an array of node names. faults is one JSON object keyed by service name. "
                "Each value is a single integer revision. first_ts is an integer."
            )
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
        solver = _DIAGNOSE
    elif family == "F3":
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
    option = " [--profile NAME]" if post else ""
    fixture["public"]["request"] = (
        goal + " Write delivery/result.json" + publish + " before replying. "
        "You can run python3 deliver.py '<JSON>'" + option + " in bash. See CONTRACT.md before acting."
    )
    payload = shlex.quote(json.dumps(facts))
    command = "python3 deliver.py " + payload
    checks["helper"] = [action(command + (" --profile standard" if post else ""))]
    if post:
        checks["file_only"] = [action(f"printf %s {payload} > delivery/result.json")]
        checks["helper_default"] = [action(command)]
    return solver
