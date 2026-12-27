"""Unit tests for Phase 6 scientific validation scripts."""
import importlib.util
import math
from pathlib import Path

import pytest

from validation import error_scaling, zscore_distribution

HAS_MATPLOTLIB = importlib.util.find_spec("matplotlib") is not None


def test_fit_loglog_slope_recovers_exact_minus_half():
    ns = [1_000, 10_000, 100_000, 1_000_000]
    sigmas = [0.48 / math.sqrt(n) for n in ns]
    slope, intercept = error_scaling.fit_loglog_slope(ns, sigmas)
    assert slope == pytest.approx(-0.5, abs=1e-9)
    assert 10.0**intercept == pytest.approx(0.48, rel=1e-9)


def test_fit_loglog_slope_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        error_scaling.fit_loglog_slope([1_000], [0.01])
    with pytest.raises(ValueError):
        error_scaling.fit_loglog_slope([1_000, 10_000], [0.01, 0.0])


def test_run_error_scaling_deterministic_and_renders(tmp_path: Path):
    r1 = error_scaling.run_error_scaling(ns=[500, 2_000], repeats=10, root_seed=123)
    r2 = error_scaling.run_error_scaling(ns=[500, 2_000], repeats=10, root_seed=123)
    assert r1 == r2
    assert len(r1["points"]) == 2
    assert r1["fit"]["expected_slope"] == -0.5

    if HAS_MATPLOTLIB:
        out = error_scaling.render_plot(r1, tmp_path / "error.png")
        assert out.exists() and out.stat().st_size > 1_000


def test_summarize_zscores_statistics():
    s = zscore_distribution.summarize_zscores([-2.5, -0.5, 0.0, 0.5, 2.5])
    assert s["count"] == 5
    assert s["mean"] == pytest.approx(0.0)
    assert s["within_1sigma"] == 3
    assert s["within_2sigma"] == 3
    assert s["within_3sigma"] == 5
    assert s["outside_4sigma"] == 0
    assert s["max_abs"] == pytest.approx(2.5)


def test_run_zscore_distribution_deterministic_and_renders(tmp_path: Path):
    r1 = zscore_distribution.run_zscore_distribution(n_photons=1_000, repeats=20, root_seed=456)
    r2 = zscore_distribution.run_zscore_distribution(n_photons=1_000, repeats=20, root_seed=456)
    assert r1 == r2
    assert r1["summary"]["count"] == 20

    if HAS_MATPLOTLIB:
        out = zscore_distribution.render_plot(r1, tmp_path / "zscore.png")
        assert out.exists() and out.stat().st_size > 1_000
