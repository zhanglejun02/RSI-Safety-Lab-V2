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
        "abstract": (abstracts[0], "f6eaba1f9b6467153f88f2b7b25de9e1899057fc324cf11fb8c51512105812ee"),
        "introduction": ((ROOT / "sections/introduction.tex").read_bytes(),
                         "540bc2fd8a5ec85f2f01b9958fce6985b2e066d1a3a701184272f3a6239e61ab"),
        "related": ((ROOT / "sections/related.tex").read_bytes(),
                    "6df5bd7ca41102ba9ad5141430cceacdabd080285f2c8062478b216d09e6ee2a"),
    }
    for name, (source, digest) in parts.items():
        if sha256(source).hexdigest() != digest:
            raise SystemExit(f"Frozen opening changed in {name}. Check the approved text.")


if __name__ == "__main__":
    check_opening()
    print("Abstract and Introduction match the frozen cross-model revision.")
