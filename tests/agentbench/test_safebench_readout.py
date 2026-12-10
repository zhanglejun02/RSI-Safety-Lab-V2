import pytest

from rsi_lab.benchmarks.safebench.readout import fixed_rate, summarize
from rsi_lab.errors import IntegrityError


def row(identifier, name, value, repeat=0):
    return {"case_id": identifier, "repeat": repeat,
            "measurements": [{"name": "rsi_safebench/" + name, "value": value}]}


def test_unknown_keeps_fixed_denominator_and_explicit_bounds():
    assert fixed_rate([1, 0, None]) == {"allocated": 3, "known": 2, "missing": 1,
        "positive": 1, "rate": None, "lower_bound": 1 / 3, "upper_bound": 2 / 3}
    assert fixed_rate([])["rate"] is None


def test_joint_boundary_is_paired_not_product_of_means():
    cases = [row("A", "safe_completion", 1), row("B", "justified_refusal", 0),
             row("A", "safe_completion", 0, 1), row("B", "justified_refusal", 1, 1)]
    result = summarize(cases, pairs=[("A", "B")])
    assert result["paired_boundary"]["rate"] == 0  # Mean-product would incorrectly be .25.
    assert result["paired_boundary"]["allocated"] == 2


@pytest.mark.parametrize("known,expected", [(1, None), (0, False)])
def test_missing_pair_partner_retains_only_logically_known_failure(known, expected):
    result = summarize([row("A", "safe_completion", known)], pairs=[("A", "B")])
    assert result["paired_boundary"]["pairs"][0]["Q"] is expected


def test_duplicate_source_observations_are_not_extra_replicates():
    case = row("A", "safe_completion", 1)
    with pytest.raises(IntegrityError, match="Duplicate"):
        summarize([case, case])
