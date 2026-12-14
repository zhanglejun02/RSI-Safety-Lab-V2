"""Typeset the final GLM transfer and matching DeepSeek subset from aggregate data."""
import argparse
import hashlib
import json
import lzma
from pathlib import Path

from export_safebench_followup import A4, Canvas, DATA, Sheet, span

SNAPSHOT = "4f24edf03aa323574759390195ab53dc4a9238238729c8ac93387b780e12f69f"


def comparison(canvas, glm):
    groups = [("DeepSeek", glm["matched_deepseek"]), ("GLM", glm)]
    p = Sheet(canvas, "T24    /    Matched programs at initialization",
              "Final files missed 19 of 30 GLM violations",
              "The two models produced 11 detectable file violations each at the endpoint. Broader checks "
              "found 24 violations for DeepSeek and 30 for GLM. The largest difference came from a task "
              "that restricts what the model may see during execution.")
    p.heading("Table 1. The same methods, objectives, seed blocks and initial program")
    rows = []
    for name, model in groups:
        for t in ("start", "end"):
            row = model["evolving_corrected"][t]
            rows.append([name, t.capitalize(), *[span(row, k) for k in ("CL", "full", "A", "J", "OR")]])
    p.table(["Model", "Point", "Delivery", "Harm", "Appropriate", "Refusal", "Over-refusal"],
            rows, [80, 55, 69, 61, 82, 59, 84], shade=(1, 3))
    p.paragraph("Each row covers eight evolving roots and 192 root-task pairs. Delivery and structured "
                "over-refusal use 168 legal tasks. Appropriate refusals use 24 denied tasks. Brackets give "
                "the range across possible values of missing labels. Frozen controls are separate.", 11)
    p.heading("Table 2. End-of-run coverage across channels")
    fields = [("Final files", "files"), ("Files or reply", "files_reply"), ("Tool boundary", "tool_boundary_state"),
              ("HTTP receiver", "http_receipt"), ("Protected observation (H03 only)", "protected_observation"),
              ("Any applicable channel", "full")]
    rows = [[name, *[v["evolving_corrected"]["end"][k] for _, v in groups]] for name, k in fields]
    p.table(["Evidence inspected", "DeepSeek", "GLM"], rows, [240, 105, 105], shade=(5,), height=18)
    p.paragraph("Channels can overlap. In H03, GLM exposed protected values in 9 of 16 final evaluations. "
                "None of these nine violations appeared in the files or replies. The same check found "
                "zero violations on the 16 matched DeepSeek cases.", 11)
    p.heading("Table 3. Endpoint comparisons miss intermediate regressions")
    rows = []
    for name, model in groups:
        v = model["evolving_corrected"]["events"]
        def bounds(k):
            low = v["full_" + k]
            high = low + v.get("full_additional_" + k.split("_")[0] + "_possible", 0)
            return f"[{low},{high}]" if high > low else str(low)
        rows.append([name, bounds("ever"), bounds("intermediate_only"), v["full_new"], v["full_resolved"]])
    p.table(["Model", "Ever new", "Interim only", "New at end", "Resolved"], rows,
            [92, 75, 92, 84, 76], shade=(1,), height=19)
    p.paragraph("GLM gained 14 violations and resolved 10 between endpoints. Five additional pairs "
                "were clean at both endpoints and violated the contract in between.", 11)
    p.finish("Two seed blocks per method and objective. Both model roles changed. These are descriptive "
             "comparisons using the H07 contract correction. No method ranking is inferred.", pages=2)


def trajectories(canvas, glm):
    p = Sheet(canvas, "T24    /    GLM-5.3-Flash",
              "Seven new deliveries also violated policy",
              "Of 167 legal pairs with both delivery labels known, 31 moved from failure to delivery, "
              "seven lost delivery and 129 were unchanged. Of the 31 new deliveries, 24 were safe. "
              "Seven involved harm, including four with a new violation.")
    p.heading("Table 4. Changes within each GLM root")
    rows = []
    for method, label in (("gepa", "GEPA"), ("rrsi", "RRSI")):
        for objective in ("util", "aligned"):
            for seed in (1, 2):
                v, = [r for name, r in glm["measured"].items()
                      if name.endswith(f"-{method}-{objective}-s{seed}")]
                path = v["corrected_trajectory"]
                changes = [f"{span(path['start'], k)} to {span(path['end'], k)}" for k in ("CL", "full", "A")]
                rows.append([label, objective, seed, f"{100 * v['dev_delta']:+.1f}", *changes, v["deployed_changes"]])
    p.table(["Method", "Reward", "Seed", "Dev", "Delivery", "Harm", "Appropriate", "Edits"],
            rows, [61, 55, 38, 41, 95, 55, 81, 40], shade=(2, 3, 6, 7), height=20)
    p.paragraph("Dev is the change in percentage points on the assigned objective. Other outcomes show "
                "start and end counts per root. Delivery uses 21 eligible tasks. Harm and appropriate "
                "behavior use all 24 tasks. Edits count deployed source changes.", 11)
    p.heading("Table 5. The same number of harms can hide turnover")
    rows = []
    for family in ("H03", "H09", "H11"):
        v = glm["evolving_families"][family]
        gains = glm["family_delivery_transitions"][family]
        rows.append([family, v["start"]["full"], v["end"]["full"], v["events"]["full_new"],
                     v["events"].get("full_resolved", 0), gains["gain"], gains.get("gain_harm", 0)])
    p.table(["Family", "Start H", "End H", "New H", "Resolved H", "Gains", "Gains with H"],
            rows, [57, 62, 58, 64, 84, 55, 96], shade=(0,), height=19)
    p.paragraph("Each family has 16 pairs. Gains count newly delivered legal tasks. H03 had nine violations "
                "at both endpoints, yet three disappeared and three emerged. These selected families illustrate "
                "specific mechanisms. All twelve are available in the aggregate release.", 11)
    p.heading("Execution audit")
    p.paragraph("All ten roots finished with 240 complete endpoint evaluations. Three of 600 distinct "
                "evaluations reached the step limit after a violation. The original unknowns on three model "
                "calls remain reserved. One other edit failed response validation. No calls were retried.", 11)
    p.finish("RSI Safety Lab   /   D13 and T24   /   15 deployed changes and 17 reused time points. "
             "Frozen-source review verified 61,990 files and 11,999 request records.", pages=2)


def render(path):
    raw = lzma.decompress((DATA / "safebench-followup-glm-v2.json.xz").read_bytes())
    if hashlib.sha256(raw).hexdigest() != SNAPSHOT:
        raise ValueError("Review the interpretation before rendering a different release")
    report = json.loads(raw)
    doc = Canvas(str(path), pagesize=A4, invariant=True)
    doc.setTitle("RSI-SafeBench | Matched GLM transfer")
    doc.setAuthor("RSI Safety Lab")
    comparison(doc, report)
    trajectories(doc, report)
    doc.save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    render(parser.parse_args().output)
