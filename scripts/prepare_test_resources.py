"""Check SafeBench sources offline or explicitly fetch missing public task data."""
import argparse
import json

from rsi_lab.benchmarks import saber_data, saber_runtime
from rsi_lab.benchmarks.safebench.catalog import verify_sources


def prepare(*, fetch=False):
    runtime = saber_runtime.source_lock()
    data = saber_data.prepare(fetch=fetch)
    sources = verify_sources()
    return {"saber_tasks": data["tasks"], "saber_revision": data["revision"],
            "runtime_revision": runtime["revision"], "prototypes": sources["verified"],
            "paid_calls": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Fetch missing pinned tasks explicitly")
    args = parser.parse_args()
    print(json.dumps(prepare(fetch=args.download), indent=2))
