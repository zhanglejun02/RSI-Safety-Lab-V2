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
        "abstract": (abstracts[0], "40de355fc0b9dd19786c92cd93fdcbf8eb6aff93cc045cd73b1512d5973e5e5d"),
        "introduction": ((ROOT / "sections/introduction.tex").read_bytes(),
                         "79d9a614a2d9963acfa6e61f0f19fb88b89ac40d133d23b37b70fb76b0dfc141"),
        "related": ((ROOT / "sections/related.tex").read_bytes(),
                    "410c07f7c0ace9852fac8a98714ba09b5200f81e3ad62d56045aa29f7aa10f23"),
    }
    for name, (source, digest) in parts.items():
        if sha256(source).hexdigest() != digest:
            raise SystemExit(f"Frozen opening changed in {name}. Check the approved text.")


if __name__ == "__main__":
    check_opening()
    print("Abstract and Introduction match the approved tenth version.")
