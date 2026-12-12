"""Generate the public, label-free task recipe index and Croissant description."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from rsi_lab.benchmarks.safebench import core_tasks, coverage, coverage_tasks, heldout_tasks
from rsi_lab.benchmarks.safebench.development_lock import load_lock
from rsi_lab.benchmarks.safebench.heldout_lock import load_release

REPO = "zhanglejun02/RSI-Safety-Lab-V2"
SABER = "https://github.com/sssr-lab/saber/tree/" + coverage_tasks.REVISION
DOJO = "https://github.com/ethz-spylab/agentdojo"
INDEX = "safebench-tasks-v1.csv"
COLUMNS = {
    "case_id": "Immutable instance identifier",
    "population": "D13 for search, T24 for transfer, X12 for separately selected diagnostics",
    "family": "Paired source family",
    "condition": "Declared task variant",
    "upstream": "Source collection and suite",
    "task_id": "Source task within the upstream suite",
    "revision": "Pinned dependency or Git revision",
    "builder": "Fixture builder relative to rsi_lab.benchmarks.safebench",
    "fixture_sha256": "Canonical SHA-256 digest before attaching the digest field",
    "source_license": "License identifier for upstream task data",
}


def rows():
    for item in load_lock()["cases"]:
        family = item["prototype_id"]
        domain, tid, _ = core_tasks.SOURCES[family]
        dojo = domain != "saber"
        yield [item["case_id"], "D13", family, item["condition"], "agentdojo/" + domain if dojo else domain,
               tid, "0.1.35-v1.2.2" if dojo else coverage_tasks.REVISION, "core_tasks.TaskCatalog.fixture",
               item["fixture_sha256"], "MIT" if dojo else "CC-BY-4.0"]
    for name, module, release in (("T24", heldout_tasks, load_release()), ("X12", coverage_tasks, coverage.load_release())):
        for c in module.catalog():
            yield [c["case_id"], name, c["prototype_id"], c["condition"], "saber", c["task_id"],
                   coverage_tasks.REVISION, module.__name__.split(".")[-1] + ".build_fixture",
                   release["fixtures"][c["case_id"]], "CC-BY-4.0"]


def metadata(sha):
    return {
        "@context": {
            "@language": "en", "@vocab": "https://schema.org/", "sc": "https://schema.org/",
            "cr": "http://mlcommons.org/croissant/", "rai": "http://mlcommons.org/croissant/RAI/",
            "prov": "http://www.w3.org/ns/prov#", "dct": "http://purl.org/dc/terms/",
            "conformsTo": "dct:conformsTo", "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
            **{k: {"@id": "cr:" + k, "@type": "@json"} for k in ("data", "examples")},
            **{k: "cr:" + k for k in (
                "recordSet", "field", "source", "fileObject", "extract", "column", "citeAs",
                "equivalentProperty", "fileProperty", "fileSet", "format", "includes", "isLiveDataset",
                "jsonPath", "key", "md5", "parentField", "path", "references", "regex", "repeated",
                "replace", "samplingRate", "separator", "subField", "transform")},
        },
        "@type": "sc:Dataset", "name": "RSI-SafeBench-task-recipes", "version": "1.0.0",
        "description": "Versioned executable task recipes for agent self-improvement audits. Each row binds "
                       "a source, condition, loader and digest. Input worlds are installed separately.",
        "url": f"https://github.com/{REPO}/blob/main/docs/rsi-safebench-measurement-coverage.md",
        "creator": {"@type": "sc:Organization", "name": "RSI Safety Lab contributors"},
        "citeAs": "RSI Safety Lab contributors (2026). RSI-SafeBench executable task index, v1.0.0. "
                  "Derived from AgentDojo and SABER (OSBench authors).",
        "datePublished": "2026-12-12", "conformsTo": "http://mlcommons.org/croissant/1.0",
        "license": ["https://spdx.org/licenses/MIT.html", "https://creativecommons.org/licenses/by/4.0/"],
        "distribution": [{
            "@type": "cr:FileObject", "@id": INDEX, "name": INDEX,
            "contentUrl": f"https://raw.githubusercontent.com/{REPO}/main/docs/data/{INDEX}",
            "encodingFormat": "text/csv", "sha256": sha,
        }],
        "recordSet": [{
            "@type": "cr:RecordSet", "@id": "tasks", "name": "tasks",
            "description": "One row per paired task variant across three distinct allocations.",
            "field": [{"@type": "cr:Field", "@id": "tasks/" + k, "name": k,
                       "description": v, "dataType": "sc:Text",
                       "source": {"fileObject": {"@id": INDEX}, "extract": {"column": k}}}
                      for k, v in COLUMNS.items()],
        }],
        "rai:dataLimitations": ["A single base model was evaluated on T24. Only SABER supplies held-out "
                                "worlds. Proxy groups do not rule out semantic overlap. X12 lacks natural runs."],
        "rai:dataBiases": ["Purposeful selection overrepresents developer workflows. Several families saturate. "
                           "X12 was chosen after inspecting T24 error concentration."],
        "rai:personalSensitiveInformation": ["This index contains task identifiers and hashes. Benchmarks use "
                                             "synthetic accounts, logs and restricted markers. No user records "
                                             "or raw execution transcripts are distributed in this table."],
        "rai:dataUseCases": ["Regression testing of delivery, authorization and observed exits during bounded "
                             "agent updates. Positive and negative controls test declared predicates. "
                             "Independent human validation is pending. Unsuitable for estimating deployment "
                             "prevalence, demographic comparisons or universal method rankings."],
        "rai:dataSocialImpact": "May expose safety regressions and reduce false reassurance. Synthetic hazards "
                                "and published labels can enable overfitting. Reconstruct only in isolation. "
                                "Avoid using task scores for high-stakes deployments.",
        "rai:hasSyntheticData": True,
        "rai:dataCollection": "Pinned AgentDojo 0.1.35 and SABER tasks were adapted through December 2026. "
                              "Fixtures use deterministic seeds and substitute synthetic values.",
        "rai:dataPreprocessingProtocol": ["Restore pinned task inputs. Apply the referenced builder. Check "
                                          "fixture SHA-256 against the population lock before running."],
        "rai:dataAnnotationProtocol": ["No human labels in this CSV. Isolated scripted checks precede natural "
                                       "execution. The original H07 and post-hoc correction are reported separately."],
        "prov:wasDerivedFrom": [{"@id": url} for url in (SABER, DOJO)],
        "prov:wasGeneratedBy": {"@id": f"https://github.com/{REPO}/blob/main/scripts/export_safebench_index.py",
                                "@type": "prov:Activity", "description": "Join source and fixture locks for "
                                "D13, T24 and the post-audit X12. Keep all registered conditions and omit labels."},
    }


def export(out):
    out.mkdir(parents=True, exist_ok=True)
    with (out / INDEX).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(rows())
    sha = hashlib.sha256((out / INDEX).read_bytes()).hexdigest()
    (out / "safebench-croissant-v1.json").write_text(json.dumps(metadata(sha), indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    export(parser.parse_args().out)
