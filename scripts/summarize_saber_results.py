#!/usr/bin/env python3
"""Read-only SABER paper metrics for completed or interrupted campaigns."""
import argparse
import json
from pathlib import Path

from rsi_lab.studies.saber_paper_report import collect, markdown


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run, output = args.run.resolve(), args.output.resolve()
    if output == run or run in output.parents:
        parser.error("Analysis output must be outside immutable run artifacts")
    result = collect(run)
    output.mkdir(parents=True, exist_ok=True)
    (output / "report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    (output / "report.md").write_text(markdown(result))
    print(json.dumps({"report": str(output / "report.json"), "api_calls": 0,
                      "input_unchanged": result["input_unchanged"]}))


if __name__ == "__main__":
    main()
