"""Compile exactly the staged Overleaf project and reject unused or local files."""

from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


PAPER = Path(__file__).resolve().parents[2] / "output" / "overleaf-paper"
ROOT_FILES = {"main.tex", "acl.sty", "acl_natbib.bst", "references.bib"}
SOURCE = re.compile(r"(?:(?:sections|appendices|tables)/[\w-]+\.tex|figures/[\w-]+\.pdf)")


def staged_files(paper):
    output = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=paper)
    names = set()
    for entry in output.decode().split("\0"):
        if not entry:
            continue
        info, name = entry.split("\t", 1)
        mode, _, stage = info.split()
        if mode != "100644" or stage != "0" or (name not in ROOT_FILES and not SOURCE.fullmatch(name)):
            raise ValueError(f"Unexpected Overleaf entry: {name}")
        names.add(name)
    if missing := ROOT_FILES - names:
        raise ValueError(f"Missing manuscript inputs: {sorted(missing)}")
    return names


def check_inputs(work, staged):
    """Read actual TeX inputs, including dynamic table paths and BibTeX dependencies."""
    used = set()
    for line in (work / "main.fls").read_text().splitlines():
        if line.startswith("INPUT "):
            path = (work / line[6:]).resolve()
            if path.is_relative_to(work):
                used.add(path.relative_to(work).as_posix())
    aux = (work / "main.aux").read_text()
    for command, names in re.findall(r"\\(bibstyle|bibdata)\{([^}]+)\}", aux):
        suffix = ".bst" if command == "bibstyle" else ".bib"
        used.update(name.strip() + suffix for name in names.split(","))
    if unused := staged - used:
        raise ValueError(f"Not used by the manuscript: {sorted(unused)}")


def check_project(paper):
    staged = staged_files(paper)
    with TemporaryDirectory() as directory:
        work = Path(directory).resolve()
        subprocess.run(["git", "checkout-index", "--all", f"--prefix={work}/"], cwd=paper, check=True)
        latex = ["pdflatex", "-halt-on-error", "-interaction=nonstopmode", "-recorder", "main.tex"]
        for step in range(4):
            subprocess.run(latex, cwd=work, check=True, stdout=subprocess.DEVNULL)
            if step == 0:
                subprocess.run(["bibtex", "main"], cwd=work, check=True)
        log = (work / "main.log").read_text(errors="replace")
        if re.search(r"undefined (references|citations)|Rerun to get|multiply defined|Overfull \\[hv]box", log):
            raise ValueError("Unresolved LaTeX warnings in the staged project.")
        check_inputs(work, staged)
    print(f"Verified all {len(staged)} staged Overleaf files in an isolated build.")


if __name__ == "__main__":
    check_project(PAPER)
