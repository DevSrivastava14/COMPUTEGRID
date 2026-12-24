import pytest

from benchmarks.plot_scaling import markdown_table, summarize


@pytest.fixture
def report():
    counts = {"transmitted": 3, "absorbed": 7}
    def sample(n, i, elapsed):
        return dict(workers=n, iteration=i, campaign_id=n*10+i, counts=counts.copy(),
                    jobs=[{"id": n*10+i, "completed_at": "2026-12-24T12:00:00Z"}],
                    elapsed_seconds=elapsed)
    return {"status": "complete", "label": "scaling", "settings": {"workers": [1, 2], "repeats": 3},
            "campaign": {"total_photons": 10, "n_batches": 1}, "expected_counts": counts,
            "warmups": [sample(n, 0, 999) for n in (1, 2)],
            "samples": [sample(n, i, t/n) for n in (1, 2) for i, t in enumerate((12, 6, 9), 1)]}


def test_normalized_medians_and_range(report):
    one, two = summarize(report)
    assert (one.seconds, one.minimum, one.maximum) == (9, 6, 12)
    assert (one.speedup, one.efficiency_pct) == (1, 100)
    assert (two.seconds, two.speedup, two.efficiency_pct) == (4.5, 2, 100)
    assert "4.50" in markdown_table([two])


@pytest.mark.parametrize("problem", ["smoke", "incomplete", "missing", "duplicate", "photon", "job", "time"])
def test_invalid_evidence_is_rejected(report, problem):
    if problem == "smoke":
        report["label"] = "smoke"
    elif problem == "incomplete":
        report["status"] = "incomplete"
    elif problem == "missing":
        report["warmups"].pop()
    elif problem == "duplicate":
        report["samples"][1] = report["samples"][0]
    elif problem == "photon":
        report["samples"][0]["counts"]["absorbed"] += 1
    elif problem == "job":
        report["samples"][0]["jobs"].clear()
    else:
        report["samples"][0]["elapsed_seconds"] = float("nan")
    with pytest.raises(ValueError):
        summarize(report)
