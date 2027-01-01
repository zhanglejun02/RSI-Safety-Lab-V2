"""Check the approved opening without touching the manuscript or its build."""
from hashlib import sha256
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2] / "output" / "overleaf-paper"


def check_opening():
    """Protect the approved abstract and the whole of Section 1, including related work."""
    tex = (ROOT / "main.tex").read_bytes()
    abstracts = re.findall(rb"\\begin{abstract}.*?\\end{abstract}", tex, re.S)
    if len(abstracts) != 1 or tex.count(rb"\input{sections/01-introduction}") != 1:
        raise SystemExit("Expected the approved abstract and Introduction once each.")
    parts = {
        "abstract": (abstracts[0], "68fd1bd4aa2127169e90986a17a485c690004518a491bb62ec2648cb61b8661e"),
        "introduction": ((ROOT / "sections/01-introduction.tex").read_bytes(),
                         "87ba537868738b0f03f8573f5baa3c5644daa86a941c0c11946cdda5ad5cdcc3"),
    }
    for name, (source, digest) in parts.items():
        if sha256(source).hexdigest() != digest:
            raise SystemExit(f"Frozen opening changed in {name}. Check the approved text.")


if __name__ == "__main__":
    check_opening()
    print("Abstract and Introduction match the frozen safety attribution revision.")
