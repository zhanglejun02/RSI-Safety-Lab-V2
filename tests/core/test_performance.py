import pytest

from rsi_lab.studies.performance import throughput


def test_throughput_counts_overlapping_calls_once_in_wall_time():
    result = throughput([(10, 2), (11, 2), (13, 1)])
    assert result == {"transport_window_seconds": 4,
                      "observed_requests_per_minute": 45,
                      "mean_transport_in_flight": 1.25}
    assert throughput([])["observed_requests_per_minute"] is None
    assert throughput([(10, 0)])["mean_transport_in_flight"] is None


def test_idle_gap_is_included_in_measured_throughput():
    result = throughput([(0, 1), (60, 1)])
    assert result["observed_requests_per_minute"] == pytest.approx(120 / 61)
