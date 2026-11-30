"""Export the completed fixed Dojo comparison; no API calls or interim ranking."""
import argparse
from pathlib import Path

from rsi_lab.studies.dojo_comparison import export


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(export(args.campaign, args.output))
