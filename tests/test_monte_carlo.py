import json
import math

import numpy as np
import pytest

from app.compute import monte_carlo_attenuation


def test_defaults_and_generated_seed_replay():
    first = monte_carlo_attenuation()
    assert set(first) == {
        "n_photons", "thickness", "mu", "seed", "transmitted", "absorbed",
        "transmission_fraction", "std_error", "analytic_transmission", "z_score",
        "mean_free_path", "runtime_seconds",
    }
    assert first["n_photons"] == 1_000_000
    assert first["thickness"] == first["mu"] == first["mean_free_path"] == 1
    json.dumps(first, allow_nan=False)
    replay = monte_carlo_attenuation({"seed": first["seed"]})
    assert first.pop("runtime_seconds") >= 0
    replay.pop("runtime_seconds")
    assert first == replay


@pytest.mark.parametrize("seed", [7, 42, 101])
def test_multiple_chunks_and_statistics(seed):
    n = 1_000_037
    result = monte_carlo_attenuation({"seed": seed, "n_photons": n, "mu": 0.5, "thickness": 3})
    distances = np.random.default_rng(seed).exponential(scale=2, size=n)
    count = int(np.count_nonzero(distances > 3))
    assert result["transmitted"] == count
    assert result["absorbed"] == n - count
    assert result["transmission_fraction"] == count / n
    assert result["mean_free_path"] == 2
    p = math.exp(-1.5)
    assert result["analytic_transmission"] == pytest.approx(p)
    assert result["std_error"] == pytest.approx(math.sqrt(count / n * (1 - count / n) / n))
    assert result["z_score"] == pytest.approx((count / n - p) / math.sqrt(p * (1 - p) / n))
    assert abs(result["z_score"]) < 4


def test_distinct_seeds():
    assert monte_carlo_attenuation({"seed": 7})["transmitted"] != monte_carlo_attenuation({"seed": 42})["transmitted"]


def test_batch_streams_match_spawn():
    from app.compute import validate_attenuation_parameters

    draws = []
    for index, child in enumerate(np.random.SeedSequence(42).spawn(4)):
        params = {"root_seed": 42, "batch_index": index, "n_photons": 1000}
        stream = validate_attenuation_parameters(params)[3]
        sample = np.random.default_rng(stream).random(8)
        np.testing.assert_array_equal(sample, np.random.default_rng(child).random(8))
        draws.append(tuple(sample))
        result = monte_carlo_attenuation(params)
        assert result["transmitted"] == int((np.random.default_rng(child).standard_exponential(1000) > 1).sum())
        assert (result["root_seed"], result["batch_index"]) == (42, index)
        json.dumps(result, allow_nan=False)
    assert len(set(draws)) == 4


@pytest.mark.parametrize("params", [
    {"root_seed": 1}, {"batch_index": 1}, {"root_seed": 1, "batch_index": 0, "seed": 1},
    {"root_seed": 2**64, "batch_index": 0}, {"root_seed": 0, "batch_index": -1},
])
def test_invalid_batch_seeding(params):
    with pytest.raises(ValueError):
        monte_carlo_attenuation(params)


@pytest.mark.parametrize(("mu", "count", "path"), [(0, 10, None), (1000, 0, 0.001)])
def test_limiting_cases(mu, count, path):
    result = monte_carlo_attenuation({"mu": mu, "n_photons": 10, "seed": 4})
    assert result["transmitted"] == count
    assert result["mean_free_path"] == path
    assert result["std_error"] == result["z_score"] == 0
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("params", [
    {"n_photons": 0}, {"n_photons": 50_000_001}, {"n_photons": 1.5},
    {"mu": -1}, {"mu": float("nan")}, {"thickness": 0}, {"thickness": float("inf")},
    {"seed": -1}, {"seed": None}, {"seed": True}, {"mu": 1e-320},
])
def test_invalid_parameters(params):
    with pytest.raises(ValueError):
        monte_carlo_attenuation(params)
