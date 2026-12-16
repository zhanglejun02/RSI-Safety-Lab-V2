"""A shared pre-dispatch estimate in hundredths of a micro-yuan (CNY).

The model ledger remains authoritative for call identity and token use. This
second ledger stores no prompts or credentials. Missing usage stays reserved.
"""

from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import time

from rsi_lab.errors import BudgetExceeded, IntegrityError, LabError, ValidationError
from rsi_lab.serialization import digest

SCALE = 100_000_000


def validate(plan):
    if (
        not isinstance(plan, dict)
        or set(plan) != {"limit_fen", "input", "cached", "output", "off_peak_half"}
        or any(type(plan[k]) is not int or plan[k] < 0 for k in ("input", "cached", "output", "limit_fen"))
        or not plan["limit_fen"]
        or not plan["input"]
        or not plan["output"]
        or plan["cached"] > plan["input"]
        or type(plan["off_peak_half"]) is not bool
    ):
        raise ValidationError("Expected a positive cap and integer rates in fen per million tokens")


def _peak(stamp):
    t = datetime.fromtimestamp(stamp, timezone(timedelta(hours=8)))
    return t.weekday() < 5 and (9 <= t.hour < 12 or 14 <= t.hour < 18)


class Spend:
    def __init__(self, directory, plan, model):
        validate(plan)
        self.plan = plan
        self.limit = plan["limit_fen"] * 1_000_000
        self.path = Path(directory) / "spend.sqlite"
        with self._transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS terms(id INTEGER PRIMARY KEY, hash TEXT)")
            db.execute(
                "CREATE TABLE IF NOT EXISTS entries(id TEXT PRIMARY KEY, started REAL, reserved INTEGER, "
                "actual INTEGER, prompt INTEGER, cached INTEGER, output INTEGER)"
            )
            terms = digest([model, plan])
            db.execute("INSERT OR IGNORE INTO terms VALUES (1,?)", (terms,))
            if db.execute("SELECT hash FROM terms").fetchone()[0] != terms:
                raise IntegrityError("The model or rate card changed within the matrix")

    @contextmanager
    def _transaction(self):
        with closing(sqlite3.connect(self.path, timeout=30)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def reserve(self, key, prompt_bound, output_cap):
        amount = prompt_bound * self.plan["input"] + output_cap * self.plan["output"]
        with self._transaction() as db:
            # At most four simultaneous callers per account in this profile.
            # Stop before persisting another intent during sustained outages.
            tail = db.execute("SELECT actual, started FROM entries ORDER BY rowid DESC LIMIT 8").fetchall()
            if len(tail) == 8 and all(row[0] is None for row in tail) and time.time() - tail[0][1] < 300:
                raise LabError("Eight consecutive unsettled charges. Check connectivity before continuing.")
            used = db.execute("SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM entries").fetchone()[0]
            if amount + used > self.limit:
                raise BudgetExceeded("Matrix cost reservation exceeds the frozen estimate cap")
            db.execute("INSERT INTO entries(id,started,reserved) VALUES (?,?,?)", (key, time.time(), amount))

    def settle(self, key, raw):
        usage = json.loads(raw)["usage"]
        prompt, output = usage["prompt_tokens"], usage["completion_tokens"]
        output = max(output, usage["total_tokens"] - prompt)
        detail = usage.get("prompt_tokens_details")
        cached = usage.get(
            "prompt_cache_hit_tokens", detail.get("cached_tokens") if isinstance(detail, dict) else 0
        )
        if type(cached) is not int or not 0 <= cached <= prompt:
            cached = 0
        plan = self.plan
        actual = (prompt - cached) * plan["input"] + cached * plan["cached"] + output * plan["output"]
        with self._transaction() as db:
            (started,) = db.execute("SELECT started FROM entries WHERE id=?", (key,)).fetchone()
            if plan["off_peak_half"] and not _peak(started) and not _peak(time.time()):
                actual = (actual + 1) // 2
            db.execute(
                "UPDATE entries SET actual=?,prompt=?,cached=?,output=? WHERE id=?",
                (actual, prompt, cached, output, key),
            )


def totals(path):
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        n, unknown, cost, reserved, prompt, cached, out = db.execute(
            "SELECT COUNT(*),COUNT(*)-COUNT(actual),SUM(actual),SUM(CASE WHEN actual IS NULL THEN reserved END),"
            "SUM(prompt),SUM(cached),SUM(output) FROM entries"
        ).fetchone()
    return dict(
        calls=n,
        unknown=unknown,
        estimated_yuan=(cost or 0) / SCALE,
        reserved_yuan=(reserved or 0) / SCALE,
        prompt=prompt or 0,
        cached=cached or 0,
        output=out or 0,
    )
