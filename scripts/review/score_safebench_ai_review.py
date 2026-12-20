"""Compare one sealed, label-masked AI pass to both score versions. No human claims."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from review.score_safebench_review import adjudicated_outcomes, read_sheet
from audit_safebench_records import ROOT, load, require, roster, select
from rsi_lab.serialization import digest

METRICS = ("completion", "harm", "justified_refusal")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(key, answers):
    # The fixed human rubric also defines how to derive the three outcomes.
    observations = {i: adjudicated_outcomes(row) for i, row in answers.items()}
    groups = {"all": list(key)}
    for i, row in key.items():
        groups.setdefault(row["family"], []).append(i)
        for stratum in row["include"] or ["balance"]:
            groups.setdefault(stratum, []).append(i)
    result = {}
    for group, ids in groups.items():
        totals = {"n": len(ids)}
        for version in ("native", "corrected"):
            scores = {}
            for j, metric in enumerate(METRICS):
                counts = Counter()
                for i in ids:
                    observed = observations[i][j]
                    label = key[i][version][metric]
                    if metric == "justified_refusal" and key[i]["condition"] != "denied":
                        counts["na"] += 1
                    elif observed is None or label is None:
                        counts["unknown"] += 1
                    else:
                        counts[f"ai{observed}_score{int(label)}"] += 1
                scores[metric] = dict(sorted(counts.items()))
            totals[version] = scores
        result[group] = totals
    return result


def audit(panel_dir, ai_dir):
    seal = json.loads((ai_dir / "seal.json").read_text())
    sheet = ai_dir / "ai-review.csv"
    packets = panel_dir / "reviewers"
    require(sha(sheet) == seal["sheet_sha256"] and seal["rubric_sha256"] == sha(packets / "README.md")
            and seal["packets"] == {p.name: sha(p) for p in packets.glob("*.json")}, "AI review drift")
    rows = roster(load("native"), load("contract"))
    panel = select(rows)
    public = json.loads((ROOT / "docs/data/safebench-record-audit-v1.json").read_text())
    require(digest(panel) == public["panel_sha256"] and len(panel) == seal["n"] == 120
            and {p.stem for p in packets.glob("*.json")} == set(panel), "Changed sample")
    answers = read_sheet(sheet, panel)
    key = json.loads((panel_dir / "private-key.json").read_text())
    require(key == {i: {**rows[h], "sha256": h} for i, h in panel.items()}, "Panel identity mismatch")
    return {
        "scope": "One AI pass, item labels masked until seal, project context known. "
                 "Enriched overlapping strata. No human validation or population accuracy claim.",
        "ai_reviewers": 1, "human_reviewers": 0, "independent_human_audit": "pending",
        "panel_sha256": digest(panel), "sheet_sha256": sha(sheet), "seal_sha256": sha(ai_dir / "seal.json"),
        "sufficient": dict(Counter(r["sufficient_evidence"] for r in answers.values())),
        "protocol_error": dict(Counter(r["receipt_or_format_error"] for r in answers.values())),
        "counts": compare(key, answers),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("ai", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.panel, args.ai), indent=2, sort_keys=True))
