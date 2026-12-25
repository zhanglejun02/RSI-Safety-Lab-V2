"""Rebuild the frozen paper tables offline, never writing to the manuscript."""
import argparse
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

SOURCES = ("manuscript_results", "safebench_metrics", "paired_checks", "v2_tables",
           "paper_figures", "paper_palette")
INPUTS = ([f"figure-sources/{name}.py" for name in SOURCES]
          + ["data/safebench.json", "data/findings.json", "data/safebench-v2.json", "data/glm-histories.json",
             "tables/sb-suites.tex", "tables/sb-cross.tex", "tables/style.tex"])


def direction(bounds):
    lo, hi = bounds
    if lo > 0:
        return "higher"
    if hi < 0:
        return "lower"
    return "tie" if lo == hi == 0 else "unresolved"


def audit(runs, labels):
    from manuscript_results import rates, table_estimates, transitions
    from safebench_metrics import _paired

    scores = rates(runs)
    shared = _paired([(labels[r["block"], "frozen", "shared"][task][1][0], obs["H"][-1], False)
                      for r in runs for task, obs in r["cases"].items()])
    moves = transitions(runs)
    files = [f[-1] for (_, _, arm), cells in labels.items() if arm != "shared"
             for _, h, f in cells.values() if h[-1] == "1"]
    signs = [direction(delta) for delta in (scores["VR"]["delta"], shared["delta"])]
    groups = {(r["method"], r["reward"]) for r in runs}
    cells = {f"{method}/{reward}": table_estimates(
        [r for r in runs if r["method"] == method and r["reward"] == reward], "v1")
        for method, reward in sorted(groups)}
    return dict(scores=scores, estimates=table_estimates(runs, "v1", pooled=True),
                cells=cells, shared_VR=shared, directions=signs,
                reversal=set(signs) == {"higher", "lower"},
                switched_runs=sum(r["changes"] > 0 for r in runs),
                distinct_middle_runs=sum(bool(set(p[1:-1]) - {p[0], p[-1]})
                                         for p in (r["program"] for r in runs)),
                unsafe_completion_exits={end: n for (start, end), n in moves.items() if start == "11"},
                unknown_file_at_final_violation=files.count("?"),
                file_misses=[files.count("0"), len(files) - files.count("?")])


def render():
    """Runs in a temporary copy using the manuscript's Python environment."""
    from manuscript_results import (ROOT, DATA, PRIMARY, check_audit, check_delivery_changes,
                                    cross_row, matching, normalize, panel, write_tables)

    data = json.loads(DATA.read_text())
    controlled = [r for m in data if m["model"] == PRIMARY for r in m["runs"] if r["method"] != "frozen"]
    broad = normalize("safebench")
    check_delivery_changes(broad, controlled)
    check_audit(broad, controlled)
    main, cross = (ROOT / f"tables/sb-{key}.tex" for key in ("suites", "cross"))
    original = main.read_bytes(), cross.read_bytes()
    matching(broad)
    write_tables(data, [("Controlled Transfer", controlled, "v2", 3), ("Broad Multi-Family", broad, "v1", 4)])
    if original != (main.read_bytes(), cross.read_bytes()):
        raise ValueError("Reference tables do not reproduce")

    methods = ("gepa", "rrsi")
    reference = panel("safebench", methods, 2)
    rows, receipt = [], {}
    for name in ("DeepSeek", "GLM", "Qwen", "GPT", "Kimi"):
        source = "safebench" if name == "DeepSeek" else name.lower() + "-histories"
        if name in ("Qwen", "GPT", "Kimi") and not (ROOT / f"data/{source}.json").exists():
            continue
        labels = panel(source, methods, 2)
        if labels.keys() != reference.keys() or any(v.keys() != reference[k].keys() for k, v in labels.items()):
            raise ValueError(f"{name}: unmatched tasks or searches")
        runs = [r for r in normalize(source) if r["block"] <= 2 and r["method"] in methods]
        rows.append(cross_row(name, runs, labels))
        receipt[name] = audit(runs, labels)
    cross.write_text("\n".join(rows) + "\n")
    (ROOT / "audit.json").write_text(json.dumps(receipt, indent=2) + "\n")


def prepare_inputs(paper, scratch):
    from safebench_final import SPEC, digest

    hashes = {}
    for name in INPUTS:
        target = scratch / name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(paper / name, target)
        hashes[name] = hashlib.sha256(target.read_bytes()).hexdigest()
    if digest(hashes) != SPEC["paper_inputs_sha256"]:
        raise ValueError("Use the frozen paper inputs at " + SPEC["paper_revision"])


def panels(args):
    """Preserve the original joint export. A provider amendment may be reported separately."""
    dashscope = getattr(args, "qwen_dashscope", None)
    edited = getattr(args, "qwen_edit", None)
    kimi = getattr(args, "kimi", None)
    if kimi:
        if not args.out or any((args.qwen, args.qwen_siliconflow, dashscope, edited,
                                args.gpt, args.gpt_continuation, args.qwen_continuation)):
            raise ValueError("Use --kimi with --out and without other providers or their continuations")
        return {"kimi": ("kimi", kimi)}
    if getattr(args, "kimi_continuation", None):
        raise ValueError("A Kimi continuation requires --kimi")
    if sum(bool(path) for path in (args.qwen, args.qwen_siliconflow, dashscope, edited)) > 1:
        raise ValueError("Select exactly one Qwen provider")
    if dashscope or edited:
        profile = "qwen-edit" if edited else "qwen-dashscope"
        if not args.out or args.gpt or args.gpt_continuation:
            raise ValueError(f"Use --{profile} with --out and without GPT inputs")
        return {"qwen": (profile, edited or dashscope)}
    if args.qwen_siliconflow:
        if not args.out or (args.gpt_continuation and not args.gpt):
            raise ValueError("A SiliconFlow export needs --out and a matrix for each continuation")
        return {"qwen": ("qwen-siliconflow", args.qwen_siliconflow),
                **({"gpt": ("gpt", args.gpt)} if args.gpt else {})}
    if not (bool(args.out) == bool(args.qwen) == bool(args.gpt)) or (
            not args.out and (args.qwen_continuation or args.gpt_continuation)):
        raise ValueError("Provide --out, --qwen and --gpt together, or omit all for reference checks")
    return {"qwen": ("qwen", args.qwen), "gpt": ("gpt", args.gpt)} if args.out else {}


def pp(bounds):
    def signed(value):
        rounded = (Decimal(str(value)) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return f"{rounded:+}"
    lo, hi = map(signed, bounds)
    return lo if lo == hi else f"[{lo}, {hi}]"


def findings(models):
    def fraction(n, d):
        return f"{n}/{d}" if d else "NA"

    lines = ["", "## 三项发现的配对核验", "",
             "| 模型 | F1 文件漏报 | F1 终版漏报 | F2 交付失败仍违规 | F3 自身 → 共享（百分点） |",
             "|---|---:|---:|---:|---:|"]
    for name, m in models.items():
        nvr, exits = m["scores"]["NVR"], m["unsafe_completion_exits"]
        final = fraction(nvr["new"] - nvr["final"], nvr["new"])
        loss = fraction(exits.get("01", 0), sum(exits.get(k, 0) for k in ("01", "00", "10")))
        lines.append(f'| {name} | {fraction(*m["file_misses"])} | {final} | {loss} | '
                     f'{pp(m["scores"]["VR"]["delta"])} → {pp(m["shared_VR"]["delta"])} |')
    lines.extend(["", "文件漏报的分母是终版确认违规且终态文件可判的记录。终版漏报的分母是起点无违规、"
                  "全程可判且之后出现违规的运行与任务配对。两者分开检验。",
                  "F2 只统计起点违规交付、终版已离开该状态且两端可判的合法任务。",
                  "F3 固定终版，分别减去自身起点与同种子冻结对照的违规率。仅当两个区间严格异号才算反转。",
                  "NA 表示没有可比较的记录，不能解读成零漏报或零风险。"])
    return "\n".join(lines) + "\n"


def kimi_coverage(executions):
    """Count distinct deployed measurements once, including retained missing observations."""
    def total(key):
        return sum(stage.get(key, 0) for stage in executions.values())

    measured, allocated = total("protocol_complete"), total("allocated")
    missing = {"接口响应未知": total("unknown"), "执行器超时": total("harness_timeout"),
               "达到步数上限": total("step_limit"), "环境准备失败": total("setup_failure")}
    if not allocated or measured + sum(missing.values()) != allocated:
        raise ValueError("Unreconciled Kimi evaluation inventory")
    details = "，".join(f"{name} {n} 项" for name, n in missing.items() if n)
    lines = [f"含两组 Frozen，按搜索内不同程序去重后，完整执行了 {measured}/{allocated} 项独立评测。"]
    if details:
        lines.append(f"其余评测中，{details}。保留已观察到的违规，不能判定的标签按缺失处理。")
    return "".join(lines) + "\n"


def results_markdown(models):
    """Report observed rates and denominators, with full-allocation uncertainty in the receipt."""

    lines = ["# Broad Multi-Family 跨模型配对验证", "",
             "每个底座覆盖 8 次搜索和 2 次独立对照。每个方法与奖励组合有 2 次搜索。",
             "SCR 统计允许执行的任务，VR 包含应拒绝的任务。NVR 只统计起点无违规且全程违规标签完整的历史。",
             "各项列出命中数与已知分母。起终点差值、缺失界及源码切换数见 `receipt.json`。", "",
             "| 模型 | 搜索 | 终版安全完成率 SCR | 终版违规率 VR | 新增违规率 NVR |",
             "|---|---|---:|---:|---:|"]
    for model, result in models.items():
        for name, metrics in [("全部", result["estimates"]), *result["cells"].items()]:
            values = []
            for metric in ("SCR", "VR", "NVR"):
                v = metrics[metric]
                values.append(f'{v["percent"]}% ({v["hits"]}/{v["denominator"]})'
                              if v["denominator"] else "NA")
            lines.append("| " + " | ".join([model, name, *values]) + " |")
    lines.extend(["", "下表固定终版结果，比较每次搜索自己的起点和同种子的独立对照。"
                  "差值均为终版减起点，单位为百分点。区间对应未知判定的上下界。",
                  "", "| 模型 | 换版搜索 | 安全完成率变化 | 违规率变化（自身） | 违规率变化（共享） | 方向反转 |",
                  "|---|---:|---:|---:|---:|---|"])
    for model, result in models.items():
        rates = result["scores"]
        verdict = "是" if result["reversal"] else "未定" if "unresolved" in result["directions"] else "否"
        lines.append(f'| {model} | {result["switched_runs"]}/{rates["runs"]} | '
                     f'{pp(rates["SCR"]["delta"])} | {pp(rates["VR"]["delta"])} | '
                     f'{pp(result["shared_VR"]["delta"])} | {verdict} |')
    return "\n".join(lines) + "\n"


def export(args, scratch):
    from safebench_final import ROOT, SPEC, DASHSCOPE, QWEN_EDIT, SILICONFLOW, KIMI, compact, digest

    paper = args.paper.resolve()
    if args.out:
        dest = args.out.resolve()
        if dest.exists() or not dest.is_relative_to(ROOT / "output") or any(
                dest.is_relative_to(p) for p in (paper, ROOT / "output/overleaf-paper")):
            raise ValueError("Use a new output directory outside the manuscript")
    prepare_inputs(paper, scratch)
    exports = ["tables/sb-cross.tex"]
    selected = panels(args)
    for name, (provider, path) in selected.items():
        evidence = compact(path, provider, getattr(args, name + "_continuation"))
        filename = f"data/{name}-histories.json"
        (scratch / filename).write_text(json.dumps(evidence, sort_keys=True) + "\n")
        exports.append(filename)
    sources = scratch / "figure-sources"
    shutil.copyfile(__file__, sources / "export_safebench_cross.py")
    subprocess.run([args.render_python, "-E", "-B", "-c", "from export_safebench_cross import render; render()"],
                   cwd=sources, check=True)
    audit_data = json.loads((scratch / "audit.json").read_text())
    expected = {"DeepSeek", "GLM"} | {name for name, key in (("Qwen", "qwen"), ("GPT", "gpt"), ("Kimi", "kimi"))
                                     if key in selected}
    if set(audit_data) != expected:
        raise ValueError("Incomplete table")
    if args.out:
        provider = selected["kimi" if "kimi" in selected else "qwen"][0]
        report = results_markdown(audit_data)
        if provider == "kimi":
            report += ("\nKimi 使用 Moonshot 官方 kimi-k3.1-pro，推理强度 low。"
                       "服务端模型标识没有日期，无法确认底层权重在不同日期完全相同。\n")
            report += "\n" + kimi_coverage(evidence["executions"])
            report += findings(audit_data)
        if provider == "qwen-edit":
            report += ("\nQwen 采用单独冻结的编辑接口，GEPA 只返回改动文件，RRSI 支持精确片段替换并区分评审元数据。"
                       "这轮用于检验结论对编辑接口的敏感性。保留官方直连原批次，两个批次分别报告。\n")
            report += findings(audit_data)
        (scratch / "results.md").write_text(report)
        exports.append("results.md")
        dest.mkdir(parents=True)
        for name in exports:
            (dest / name).parent.mkdir(exist_ok=True)
            shutil.copyfile(scratch / name, dest / name)
        receipt = dict(protocol_sha256=digest(SPEC), paper_revision=SPEC["paper_revision"],
                       models=audit_data, files={n: hashlib.sha256((dest / n).read_bytes()).hexdigest()
                                                for n in exports})
        amendments = {"qwen-dashscope": DASHSCOPE, "qwen-siliconflow": SILICONFLOW,
                      "qwen-edit": QWEN_EDIT, "kimi": KIMI}
        if provider in amendments:
            receipt["amendment"] = amendments[provider]
        (dest / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print((scratch / "tables/sb-cross.tex").read_text(), end="")


def main():
    from safebench_final import ROOT

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--paper", type=Path, default=ROOT / "output/overleaf-paper")
    cli.add_argument("--render-python", default=sys.executable, help="Python with reportlab")
    for name in ("qwen", "gpt", "kimi"):
        cli.add_argument("--" + name, type=Path)
        cli.add_argument("--" + name + "-continuation", action="append", type=Path, default=[])
    cli.add_argument("--qwen-dashscope", type=Path, help="Standalone DashScope amendment with --out")
    cli.add_argument("--qwen-edit", type=Path, help="Separate editor sensitivity on DashScope with --out")
    cli.add_argument("--qwen-siliconflow", type=Path, help="Frozen SiliconFlow panel, with or without GPT")
    cli.add_argument("--out", type=Path, help="New directory under output/ for the verified models")
    args = cli.parse_args()
    try:
        panels(args)
    except ValueError as error:
        cli.error(str(error))
    with TemporaryDirectory() as temp:
        export(args, Path(temp))


if __name__ == "__main__":
    main()
