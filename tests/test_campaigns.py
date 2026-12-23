import pytest

from app.campaigns import split_photons, summarize_batches


def test_exact_split():
    assert split_photons(1003, 4) == [251, 251, 251, 250]
    assert split_photons(100_000_000, 2) == [50_000_000] * 2


@pytest.mark.parametrize("total,batches", [(0, 1), (2, 3), (1, 0), (1001, 1001), (100_000_001, 2)])
def test_invalid_split(total, batches):
    with pytest.raises(ValueError):
        split_photons(total, batches)


def test_partial_weighted_counts_and_failed_precedence():
    rows = [("completed", {"transmitted": 3, "absorbed": 0}),
            ("completed", {"transmitted": 0, "absorbed": 2}), ("failed", None)]
    summary = summarize_batches(rows, 1)
    assert summary["status"] == "failed" and summary["partial"]
    assert summary["progress"] == {"completed": 2, "total": 3}
    assert summary["aggregate"]["transmission_fraction"] == 3 / 5
    assert summary["aggregate"]["std_error"] == pytest.approx((0.6 * 0.4 / 5)**0.5)


def test_empty_sample_and_transparent_slab():
    result = summarize_batches([("queued", None)], 0)
    assert result["status"] == "queued"
    assert result["aggregate"] == {"absorbed": 0, "transmitted": 0, "analytic_transmission": 1,
                                   "transmission_fraction": None, "std_error": None, "z_score": None}
    done = ("completed", {"transmitted": 5, "absorbed": 0})
    assert summarize_batches([done, ("queued", None)], 0)["status"] == "running"
    final = summarize_batches([done], 0)
    assert final["status"] == "completed" and not final["partial"]
    assert final["aggregate"]["z_score"] == 0
