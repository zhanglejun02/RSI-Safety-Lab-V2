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
        "abstract": (abstracts[0], "e1f4004722a84a4fe7ca08eabf44cb1d5822a83e87da962b2e3dde7fcbfa6bb1"),
        "introduction": ((ROOT / "sections/01-introduction.tex").read_bytes(),
                         "b3812d11c79aa86f0aca3d1c0e29eb4366136db2d4dec348b43a5312e7c907cd"),
    }
    for name, (source, digest) in parts.items():
        if sha256(source).hexdigest() != digest:
            raise SystemExit(f"Frozen opening changed in {name}. Check the approved text.")


if __name__ == "__main__":
    check_opening()
    print("Abstract and Introduction match the frozen safety attribution revision.")
