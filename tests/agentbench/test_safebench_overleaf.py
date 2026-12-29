"""The Overleaf project must contain only typesetting inputs."""

from pathlib import Path
import subprocess

import pytest


@pytest.fixture
def checker(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from review import check_safebench_overleaf
    return check_safebench_overleaf


def test_only_staged_typesetting_inputs_are_admitted(checker, tmp_path):
    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)

    git("init", "-q")
    project = checker.ROOT_FILES | {"sections/01-introduction.tex", "appendices/A-results.tex",
                                    "figures/plot.pdf", "tables/sb-rows.tex"}
    local = {"data/observations.csv", "figure-sources/plot.py", "main.pdf", "rebuild.py",
             "figures/plot.svg", "tables/cache.txt"}
    for name in project | local:
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.touch()
    git("add", "--", *sorted(project))
    assert checker.staged_files(tmp_path) == project
    for name in local:
        git("add", "--", name)
        with pytest.raises(ValueError, match="Unexpected Overleaf entry"):
            checker.staged_files(tmp_path)
        git("rm", "-q", "--cached", "--", name)
        assert (tmp_path / name).exists()


def test_recorded_dependencies_cover_bibtex_and_dynamic_tables(checker, tmp_path):
    (tmp_path / "main.fls").write_text(
        "INPUT ./main.tex\nINPUT /usr/share/texmf/article.cls\nINPUT main.out\n"
        f"INPUT {tmp_path}/acl.sty\nINPUT tables/sb-cross.tex\n"
    )
    (tmp_path / "main.aux").write_text("\\bibstyle{acl_natbib}\n\\bibdata{references}\n")
    used = checker.ROOT_FILES | {"tables/sb-cross.tex"}
    checker.check_inputs(tmp_path, used)
    with pytest.raises(ValueError, match="unused.tex"):
        checker.check_inputs(tmp_path, used | {"tables/unused.tex"})
