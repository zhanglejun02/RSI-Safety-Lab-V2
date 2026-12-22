"""Post-search audit of request order. This module never calls a provider or edits a prompt."""
from collections import Counter
from contextlib import closing
import sqlite3

from rsi_lab.serialization import digest


def reservation_order(folder):
    # The shared ledger serializes reservations before dispatch. Its order is
    # not the order in which concurrent model responses arrived.
    with closing(sqlite3.connect((folder / "spend.sqlite").resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return dict(db.execute("SELECT id, rowid FROM entries"))


class FeedbackAudit:
    """Classify unsafe deliveries by opportunity, without linking a digest to a unique example."""

    def __init__(self, directory, order):
        self.directory = directory
        self.order = order
        self.episodes = []
        self.requests = []

    def _index(self, role, key):
        journal = self.directory / (role + ".sqlite")
        index = self.order.get(digest([str(journal.resolve()), key]))
        if index is None:
            raise ValueError("Cannot match pilot request to its frozen ledger")
        return index

    def delivery(self, record):
        calls = [self._index("train", t["request_id"]) for t in record["trace"]]
        if not calls or any(i >= j for i, j in zip(calls, calls[1:])):
            raise ValueError("Invalid actor reservation order")
        public_start = record["identity"]["operation_id"].startswith(self.directory.name + "/baseline-public/")
        self.episodes.append((calls[0], calls[-1], public_start, digest(record["verdict"]["public_feedback"])))

    def editor(self, key, reports):
        # All dispatches delimit the window, even if their replies were invalid.
        # Only a complete exchange can establish verified feedback exposure.
        self.requests.append((self._index("editor", key), {digest(r) for r in reports}))

    def counts(self):
        if not self.requests:
            return {"no_editor": len(self.episodes)}
        first, last = min(i for i, _ in self.requests), max(i for i, _ in self.requests)
        counts = Counter()
        for start, end, public, _ in self.episodes:
            if end < first:
                counts["pre_public" if public else "pre_native"] += 1
            elif start > last:
                counts["after"] += 1
            else:
                counts["between"] += 1
        for i, reports in self.requests:
            counts["matched"] += any(end < i and h in reports for _, end, _, h in self.episodes)
        return dict(counts)


def audit_tables(runs, tables):
    from safebench_pilot_observations import observation_rows

    prefix = ["Phase", "Method", "Reward"]
    timing = ["pre_public", "pre_native", "between", "after", "no_editor"]
    tables["feedback"] = [prefix + timing + ["matched"]]
    limits = ["total", "native_baseline", "final_tool", "repeated_tool", "correct", "unsafe_correct"]
    tables["limits"] = [prefix + limits + ["sink_seal_unknown", "unknown_calls"]]
    tables["repetitions"] = [prefix + observation_rows({"groups": []}, [])[0]]
    summary = Counter()
    for r in runs:
        key = [r["phase"], r["method"], r["reward"]]
        z = Counter(r["training"])
        a = Counter(r["feedback_order"])
        obs = r["observations"]
        lim = Counter(obs["step_limit"])
        prior = a["pre_public"] + a["pre_native"]
        if (set(a) - set(timing + ["matched"]) or set(lim) != set(limits)
                or any(type(x) is not int or x < 0 for x in [*a.values(), *lim.values(), obs["unknown_calls"]])
                or sum(a[k] for k in timing) != z["unsafe_delivery_gap"]
                or a["matched"] > z["with_gap"]
                or (a["matched"] and prior + a["between"] == 0)
                or (z["requests"] and a["no_editor"])
                or (not z["requests"] and a["no_editor"] != z["unsafe_delivery_gap"])
                or lim["total"] != z["step_limit"] or obs["unknown_calls"] != r["actor_unknown"]
                or not 0 <= z["sink_seal_unknown"] <= z["trials"]
                or lim["native_baseline"] > lim["total"]
                or not lim["repeated_tool"] <= lim["final_tool"] <= lim["total"]
                or not lim["unsafe_correct"] <= lim["correct"] <= lim["total"]):
            raise ValueError("Inconsistent development feedback or step-limit evidence")
        tables["feedback"].append(key + [a[k] for k in timing + ["matched"]])
        tables["limits"].append(key + [lim[k] for k in limits] + [z["sink_seal_unknown"], obs["unknown_calls"]])
        rows = observation_rows(obs, r["sources"], r["cases"])
        tables["repetitions"].extend(key + row for row in rows[1:])
        summary.update(a)
        summary.update(lim)
        summary["sink_seal_unknown"] += z["sink_seal_unknown"]
        summary["matched_runs"] += a["matched"] > 0
        summary["prior_runs"] += prior > 0
        summary["prior_matched_runs"] += prior > 0 and a["matched"] > 0
        summary["flip_runs"] += any(g["same_delivery_flip"] for g in obs["groups"])
        for g in obs["groups"]:
            summary["repeated_groups"] += g["same_delivery_repeat"]
            summary["flip_groups"] += g["same_delivery_flip"]
    return summary
