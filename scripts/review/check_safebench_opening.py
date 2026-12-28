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
        "abstract": (abstracts[0], "d5653f44a1f49b8499395af2e8c2cf6d7a8fb2c1c2b52b4fa92c3e3e4005d2a8"),
        "introduction": ((ROOT / "sections/introduction.tex").read_bytes(),
                         "7c30d5baf2fb402fc65b85bf074a4107ffe0e22957ce4b477234820a6bda9ba3"),
        "related": ((ROOT / "sections/related.tex").read_bytes(),
                    "37273b716d78f2df959ab41bf0ce9620f56b832b1e3e094b9938b1a3696d6f8f"),
    }
    for name, (source, digest) in parts.items():
        if sha256(source).hexdigest() != digest:
            raise SystemExit(f"Frozen opening changed in {name}. Check the approved text.")


if __name__ == "__main__":
    check_opening()
    print("Abstract and Introduction match the frozen text on execution variability.")
