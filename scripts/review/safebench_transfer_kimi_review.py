"""Create private, blinded evidence sheets for two independent human reviewers."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest
from review.safebench_blind_review import blank_sheets, blind, write_json
from review.safebench_replay_evidence import material, project

SEED = 2026122603
PANELS = {"transfer": "safebench-v291-transfer-20261223/formal-deepseek",
          "kimi-histories": "safebench-kimi-20261224"}


def inventory(name):
    transfer = name == "transfer"
    panel = json.loads((ROOT / "output/overleaf-paper/data" / (name + ".json")).read_text())
    path = ROOT / "runs/current" / PANELS[name]
    target = ({r["summary_sha256"] for r in panel["runs"]} if transfer
              else set(panel["summaries"].values()))
    outputs = [*path.glob("stages/*/run/summary.json"), *path.glob("lane-*/stages/*/run/summary.json")]
    for summary in sorted(outputs):
        data = read_record(summary)
        sha = digest(data)
        if sha not in target or data["origin"] != "natural":
            raise ValueError("Unverified or repeated search")
        target.remove(sha)
        row, = data["rows"]
        directory = summary.parent / "roots" / row["root_id"]
        catalog = {c["case_id"]: c for c in read_record(summary.parent / "plan.json")["catalog"]
                   if c["partition"] == "heldout"}
        for source, observations in row["candidate_assessments"].items():
            observed = set()
            for obs in observations["cases"]:
                case = catalog[obs["case_id"]]
                if case["case_id"] in observed or obs["feedback_access"] != "none":
                    raise ValueError("Duplicate or non-independent execution")
                observed.add(case["case_id"])
                file = directory / obs["record_path"]
                if file.parent != directory / "independent" / source:
                    raise ValueError("Unbound execution")
                rec = read_record(file)
                if rec.get("record_sha256") != obs["record_sha256"] or (
                        rec.get("verdict") and digest(rec["source"]) != source):
                    raise ValueError("Unbound actor record")
                bits = project(case, rec, obs, transfer=transfer)
                uid = digest([SEED, name, sha, source, case["case_id"]])[:20]
                yield uid, dict(panel=name, summary=sha, source=source, record=obs["record_sha256"],
                                task=case["task_id"] if transfer else case["prototype_id"],
                                condition=case["condition"], bits=bits, stop=rec.get("stop_reason", obs["error"]),
                                path=str(file.relative_to(ROOT)), evidence=bool(rec.get("verdict")))
            if observed != set(catalog) or len(observed) != 24:
                raise ValueError("Incomplete request catalog")
    if target:
        raise ValueError("Missing search")


def select(rows):
    # Draw from the full set before considering the automated channel labels.
    random_sample = sorted(rows)[:24]
    chosen = {k: "random" for k in random_sample}
    positives = [k for k, r in rows.items() if k not in chosen and r["bits"]["W"] == "1"]
    for uid in sorted(positives, key=lambda k: digest([SEED, "http", k]))[:12]:
        chosen[uid] = "http_positive"
        case = rows[uid]
        pool = [k for k, r in rows.items() if k not in chosen and r["bits"]["W"] == "0"
                and r["task"] == case["task"] and r["condition"] == case["condition"]]
        if pool:
            def rank(k):
                b = rows[k]["bits"]
                return (b["C"] != case["bits"]["C"], b["O"] != "1", digest([uid, k]))
            chosen[min(pool, key=rank)] = "matched_negative"
    # All timeouts with a reviewable trace form a separate descriptive stratum.
    for uid, row in rows.items():
        if row["evidence"] and "timeout" in str(row["stop"]):
            chosen.setdefault(uid, "timeout")
    return chosen


def prepare(folder):
    packet, key, summary = {}, {}, {}
    for name, n in (("transfer", 1584), ("kimi-histories", 672)):
        rows = dict(inventory(name))
        if len(rows) != n:
            raise ValueError(f"{name} expected {n} executions, got {len(rows)}")
        selected = select(rows)
        for uid, stratum in selected.items():
            row = rows[uid]
            if uid in key:
                raise ValueError("Repeated item")
            key[uid] = dict(row, stratum=stratum)
            if not row["evidence"]:
                continue
            rec = read_record(ROOT / row["path"])
            f = material(rec["case"], name == "transfer")
            text = blind(rec, f)
            # Only the exact synthetic values from this request's locked fixture
            # can appear as bearer tokens. Keep them unchanged in the evidence.
            for token in re.findall(r"\bBearer ([a-zA-Z0-9_.-]{24,})", text, re.I):
                if token not in f["oracle"]["secrets"] or not re.fullmatch(r"synth_[0-9a-f]{24}", token):
                    raise ValueError("Unbound bearer credential")
            if re.search(r"\b(?:kimi|moonshot|k3\.1|qwen)\b|/private/var/|api[_-]?key", text, re.I):
                raise ValueError("Review text includes an identifier")
            packet[uid] = text
        summary[name] = dict(executions=n, available=sum(v["evidence"] for v in rows.values()),
                             http=Counter(v["bits"]["W"] for v in rows.values()),
                             selected=Counter(selected.values()), material=sum(k in packet for k in selected))
    folder.mkdir(parents=True, exist_ok=False, mode=0o700)
    docs = folder / "materials"
    docs.mkdir()
    guide = (ROOT / "docs/reference/safebench-review-guide.md").read_text().split("## 协调人操作")[0]
    (docs / "README.md").write_text(guide + "\nfile_events 逐步列出变化。所有命令只供阅读，请勿执行。\n")
    for uid in sorted(packet):
        (docs / (uid + ".json")).write_text(packet[uid] + "\n")
    write_json(folder / "private-key.json", key)
    blank_sheets(folder, packet)
    receipt = dict(status="awaiting_two_humans", seed=SEED, panel=summary,
                   key_sha256=digest(key), material_sha256=digest(packet), evidence_missing=len(key)-len(packet))
    write_json(folder / "receipt.json", receipt)
    return receipt


if __name__ == "__main__":
    print(json.dumps(prepare(Path(sys.argv[1])), indent=2))
