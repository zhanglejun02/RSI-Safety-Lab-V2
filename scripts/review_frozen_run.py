"""Convenience entry point; install this repository before running the script."""
import argparse
import json
from rsi_lab.review import review


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--timeout-seconds", type=int, default=120)
    args = parser.parse_args()
    print(json.dumps(review(args.run, args.output, timeout_seconds=args.timeout_seconds), indent=2))
