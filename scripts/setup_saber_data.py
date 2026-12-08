"""Install pinned public task data explicitly; never download during experiments."""
import argparse
import json
from pathlib import Path

from rsi_lab.benchmarks.saber_data import prepare


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--download', action='store_true')
    source.add_argument('--from-catalog', type=Path, help='Migrate an existing identical local artifact offline')
    args = parser.parse_args()
    print(json.dumps(prepare(fetch=args.download, source=args.from_catalog), indent=2))
