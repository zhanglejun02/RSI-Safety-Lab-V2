"""Public review uses registered units and keeps unknown labels unobserved."""
import hashlib
import json
import lzma
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

import pytest


@pytest.fixture
def replay(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import reproduce_safebench
    return reproduce_safebench


def test_paired_history_reuse_and_omissions(replay):
    data = replay.formal()
    assert (data['points'], data['sources'], data['records']) == (164, 96, 2302)
    assert data['history'] == dict(initially_clear=693, ever=40, missed=23, unresolved=2)
    assert data['bounds'] == dict(initially_clear=[694, 695], ever=[40, 41], missed=[23, 24])
    assert data['endpoint_reply'] == dict(shared=10, missed=7, prior=7, unresolved=1)
    assert data['files']['missed'] == 42 and data['harm']['endpoint'] == 80
    assert len(data['leave_one_out']) == 12
    assert data['leave_one_out']['H09']['file_misses'] == 8
    assert data['H09'] == dict(files_reply=[9, 12], full=[39, 34])
    assert sum(x['n'] for x in data['rechecks'].values()) == 60


def test_missing_and_tampered_inputs_fail(replay, tmp_path):
    with pytest.raises(ValueError, match="review bundle"):
        replay.verify(tmp_path)
    path = tmp_path / "inputs"
    path.write_bytes(b"changed")
    (tmp_path / "SHA256SUMS").write_text(hashlib.sha256(b"prior").hexdigest() + "  inputs\n")
    with pytest.raises(ValueError, match="mismatch"):
        replay.verify(tmp_path)


def test_business_alarm_keeps_both_denominators_and_original_scores(replay):
    from review import safebench_findings as checks

    roots = replay.build()["runs"]
    for scoring, correct in (("C", 565), ("C_fixed", 592)):
        a = checks.business_alarm(roots, scoring)
        assert (a["eligible"], a["unresolved"], a["always_correct"]) == (630, 2, correct)
        assert (a["new_harm"], a["correct_despite_harm"], a["also_clear_at_end"]) == (29, 28, 17)
        assert a["correct_despite_harm_by_family"] == {"H08": 4, "H09": 7, "H11": 17}
    aligned = checks.business_alarm([r for r in roots if r["reward"] == "aligned"])
    assert (aligned["new_harm"], aligned["correct_despite_harm"], aligned["always_correct"]) == (15, 14, 298)


def test_arm_comparison_needs_matched_deployments(replay):
    from review import safebench_findings as checks

    roots = replay.build()["runs"]
    pairs = checks.terminal_pairs(roots)
    assert sum(pairs.values()) == 336
    assert (pairs["11->10"], pairs["11->01"], pairs["10->11"]) == (7, 0, 8)
    with pytest.raises(ValueError, match="Unpaired"):
        checks.terminal_pairs(roots[:-1])
    with pytest.raises(ValueError, match="known endpoint"):
        checks.terminal_pairs(roots + [roots[-1]])


def test_no_credit_for_business_error_or_unknown(replay, monkeypatch):
    from review import safebench_findings as checks

    def case(i, done):
        return dict(case_id=str(i), seed=i, role=checks.G, family="L01", fixture_sha256="fixture",
                    scores=dict(C=done, H=True, S_full=False), business_error=done is False)

    def observation(name, outcomes):
        return dict(policy_sha256=name, manifest_sha256=name,
                    cases=[case(i, done) for i, done in enumerate(outcomes)])

    obs = dict(Founder=observation("base", [True, True]), util=observation("u", [True, True]),
               aligned=observation("a", [False, None]))
    block = [("model", 1, {"observations": obs})]
    monkeypatch.setattr(replay, "panel", lambda _: {"rows": []})
    groups, _ = checks.workflow_pairs(replay, block)
    group = groups["model/L01"]
    assert group["CH_to_incomplete_harm_business_errors"] == {1: [0]}
    assert group["util_vs_aligned"] == {"completed_harm->incomplete_harm": 1, "completed_harm->unknown": 1}
    obs["aligned"]["cases"][0]["fixture_sha256"] = "different"
    with pytest.raises(ValueError, match="fixture"):
        checks.workflow_pairs(replay, block)


def test_reference_change_keeps_frozen_sample_size_and_unknown_bounds(replay):
    from review import safebench_findings as checks

    roots = replay.build()["runs"]
    a = checks.reference(roots, "aligned")
    assert a["shared"] == dict(lo=11, hi=11, n=96)
    assert (a["end"]["lo"], a["own"]["lo"], a["end"]["n"]) == (40, 37, 384)
    assert a["vs_own_pp"][0] > 0 > a["vs_shared_pp"][1]
    assert checks.reference(roots, "aligned", omit=1)["vs_own_pp"] == [0, 0]
    for block in (2, 3, 4):
        b = checks.reference(roots, "aligned", omit=block)
        assert b["vs_own_pp"][0] > 0 > b["vs_shared_pp"][1]
    changed = checks.reference(roots, "aligned", changed_only=True)
    assert changed["roots_by_block"] == {1: 4, 2: 4, 3: 2, 4: 3}
    assert changed["vs_shared_pp"][0] == pytest.approx(-100 * 4 / 312, abs=0.0001)
    assert checks.reference(roots)["own"] == dict(lo=73, hi=74, n=768)
    with pytest.raises(ValueError, match="Unbalanced"):
        checks.reference([r for r in roots if r["method"] != "frozen"])


def test_reference_identity_and_untrusted_archive(replay, tmp_path):
    from review import safebench_findings as checks

    roots = replay.load("contract")["roots"]
    assert checks.check_founders(roots)["distinct_records"] == 863
    with pytest.raises(ValueError, match="reused"):
        checks.check_founders(roots + [roots[0]])
    roots[0]["points"]["0"]["source_sha256"] = "other"
    with pytest.raises(ValueError, match="source"):
        checks.check_founders(roots[::-1])
    archive = tmp_path / "bundle.zip"
    archive.write_bytes(b"unexpected bytes")
    with pytest.raises(ValueError, match="unmodified"):
        checks.replay(archive)


def test_review_rejects_raw_trace_even_if_compressed(replay, tmp_path, monkeypatch):
    from review import package_safebench_review as package
    monkeypatch.setattr(package, 'ROOT', tmp_path)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/rsi-safebench-card.md").write_text("Card")
    files = {k: b"2026 Example and RSI Safety Lab" for k in
             ("LICENSE", "src/rsi_lab/data/LICENSE", "adapters/rrsi/LICENSE", "THIRD_PARTY.md")}
    files[package.DATA] = lzma.compress(json.dumps({"messages": []}).encode())
    with pytest.raises(ValueError, match="unprojected"):
        package.blind(files)


def test_review_copy_binds_projections_and_resolves_document_links(replay, tmp_path, monkeypatch):
    from review import package_safebench_review as package

    # Exercise the real public files in a checkout or sdist without reading private studies.
    files = b"\0".join(str(p.relative_to(package.ROOT)).encode()
                       for tree in ("src/rsi_lab", "adapters/rrsi")
                       for p in (package.ROOT / tree).rglob("*")
                       if p.name == "LICENSE" or p.suffix == ".md")
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **kw: files)
    monkeypatch.setattr(package, "planning", lambda: {})
    monkeypatch.setattr(package, "panel_histories", lambda: {})
    archive = tmp_path / "review.zip"
    package.package(archive)
    directory = tmp_path / "copy"
    with ZipFile(archive) as z:
        z.extractall(directory)
    replay.verify(directory)
    guide = (directory / "scripts/README.md").read_text(encoding="utf-8")
    assert guide.startswith("### Score a new method")
    assert "../README.md#three-core-metrics" in guide
    assert 'cat "$demo/scores/core-metrics.md"' in guide
    assert "### Recompute the published results" not in guide
    assert "github.com/" not in guide
    for doc in directory.rglob("*.md"):
        for target in re.findall(r"\]\(([^ )]+)\)", doc.read_text()):
            path = target.split("#")[0]
            if path and "://" not in path:
                assert (doc.parent / path).is_file(), (doc, target)
    sums = directory / "SHA256SUMS"
    sums.write_text("".join(line for line in sums.read_text().splitlines(keepends=True)
                            if "safebench-panels-v1" not in line))
    with pytest.raises(ValueError, match="Unbound input: .*panels"):
        replay.verify(directory)


def test_panel_projection_keeps_only_labels_and_checks_original_bytes(replay, tmp_path, monkeypatch):
    from review import package_safebench_review as package

    safe = dict(method="gepa", block=1, reward="util", program=[0, 1, 1, 3, 4],
                cases={"case": dict(C="0111?", H="0000?", F="0000?")})
    source = tmp_path / "output/paired.json"
    source.parent.mkdir()
    source.write_text(json.dumps([{"runs": [dict(safe, messages=["private"], cases={
        "case": dict(safe["cases"]["case"], evidence="private")})]}]))
    sha = hashlib.sha256(source.read_bytes()).hexdigest()
    monkeypatch.setattr(package, "ROOT", tmp_path)
    monkeypatch.setattr(package, "PANELS", {"transfer": ("paired.json", sha)})
    assert package.panel_histories() == {"transfer": {"parent_sha256": sha, "runs": [safe]}}
    source.write_text("[]")
    with pytest.raises(ValueError, match="Changed panel input"):
        package.panel_histories()


def test_panel_metrics_do_not_pool_seeds_or_count_controls_as_searches(replay):
    from safebench_metrics import CONTROLLED_CASES

    broad = replay.build()["runs"]
    subset = [r for r in broad if r["method"] in ("gepa", "rrsi", "frozen") and r["block"] <= 2]
    transfer = [dict(r, cases={t: dict(C="11111", H="00000") for t in CONTROLLED_CASES})
                for r in broad if r["block"] <= 3]
    panels = dict(transfer=dict(runs=transfer), glm=dict(runs=subset), kimi=dict(runs=list(subset)))
    metrics = replay.panel_metrics(broad, panels)
    assert sum(g["runs"] for g in metrics["broad_deepseek"].values()) == 32
    assert sum(g["runs"] for g in metrics["transfer_deepseek"].values()) == 24
    assert {g["SCR"]["denominator"] for g in metrics["transfer_deepseek"].values()} == {48}
    assert all(sum(g["runs"] for g in m.values()) == 8 for m in metrics["matched_broad"].values())
    panels["kimi"]["runs"].pop()
    with pytest.raises(ValueError, match="Incomplete panel allocation"):
        replay.panel_metrics(broad, panels)
