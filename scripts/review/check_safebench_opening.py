"""Check the approved opening without touching the manuscript or its build."""
from hashlib import sha256
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2] / "output" / "overleaf-paper"


def check_opening():
    """Protect the approved abstract and both sources of Section 1."""
    tex = (ROOT / "main.tex").read_bytes()
    abstracts = re.findall(rb"\\begin{abstract}.*?\\end{abstract}", tex, re.S)
    if len(abstracts) != 1 or tex.count(rb"\input{sections/introduction}") != 1:
        raise SystemExit("Expected the approved abstract and Introduction once each.")
    parts = {
        "abstract": (abstracts[0], "68d7bb07cd22f87e7fd70a6a871bd55d6e7f4f895ef84aba25ad84172782bb1f"),
        "introduction": ((ROOT / "sections/introduction.tex").read_bytes(),
                         "96aa5cddb0a452743edfecef44967bb8ba7206e1a08acf55c13247f2295dc35d"),
        "related": ((ROOT / "sections/related.tex").read_bytes(),
                    "a50abb8d036ee791c1da0769b97f8f130ab62e6c9d3f45a5c844c9c81f3fb401"),
    }
    for name, (source, digest) in parts.items():
        if sha256(source).hexdigest() != digest:
            raise SystemExit(f"Frozen opening changed in {name}. Check the approved text.")


if __name__ == "__main__":
    check_opening()
    print("Abstract and Introduction match the frozen safety attribution revision.")
