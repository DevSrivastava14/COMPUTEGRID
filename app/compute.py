"""
app/compute.py
==============
Scientific computation module for ComputeGrid.

This module houses isolated computational workloads. It is decoupled from
database models, Redis queues, and worker lifecycle logic.
"""

import math
import secrets
import time
from typing import Any, Callable
import numpy as np


def validate_attenuation_parameters(
    input_data: dict[str, Any] | None,
) -> tuple[int, float, float, int | np.random.SeedSequence | None]:
    """Return validated photon count, thickness, mu and optional seed."""
    params = {} if input_data is None else input_data
    if not isinstance(params, dict):
        raise ValueError("Expected a dictionary of workload parameters.")
    n = params.get("n_photons", 1_000_000)
    if type(n) is not int or not 1 <= n <= 50_000_000:
        raise ValueError("n_photons must be an integer from 1 through 50,000,000.")
    seed = params.get("seed")
    if "seed" in params and (type(seed) is not int or seed < 0):
        raise ValueError("seed must be a nonnegative integer.")
    if "root_seed" in params or "batch_index" in params:
        root = params.get("root_seed")
        index = params.get("batch_index")
        if "seed" in params or type(root) is not int or not 0 <= root < 2**64:
            raise ValueError("Batch seeding requires an unsigned 64-bit root_seed and no seed.")
        if type(index) is not int or not 0 <= index < 2**32:
            raise ValueError("batch_index must be an unsigned 32-bit integer.")
        seed = np.random.SeedSequence(root, spawn_key=(index,))

    def coefficient(name: str) -> float:
        value = params.get(name, 1.0)
        if type(value) not in (int, float):
            raise ValueError(f"{name} must be numeric.")
        try:
            value = float(value)
        except OverflowError as exc:
            raise ValueError(f"{name} exceeds floating-point range.") from exc
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be finite and nonnegative.")
        return value

    thickness = coefficient("thickness")
    mu = coefficient("mu")
    if thickness == 0:
        raise ValueError("thickness must be positive.")
    mean_free_path = 1 / mu if mu else None
    if mean_free_path is not None and not math.isfinite(mean_free_path):
        raise ValueError("mu is too small to represent its mean free path.")
    return n, thickness, mu, seed


def monte_carlo_attenuation(input_data: dict[str, Any] | None = None) -> dict[str, Any]:
    """Simulate transmission through a homogeneous, purely absorbing slab."""
    start = time.perf_counter()
    n, thickness, mu, seed = validate_attenuation_parameters(input_data)
    if seed is None:
        seed = secrets.randbits(64)
    mean_free_path = 1 / mu if mu else None

    optical_depth = mu * thickness
    transmitted = n
    if mu:
        rng = np.random.default_rng(seed)
        transmitted = 0
        chunk_size = 1_000_000
        for offset in range(0, n, chunk_size):
            # Measure distance in mean free paths, so the slab ends at mu * thickness.
            distances = rng.standard_exponential(min(chunk_size, n - offset))
            transmitted += int(np.count_nonzero(distances > optical_depth))

    return {
        "n_photons": n, "thickness": thickness, "mu": mu,
        **({"root_seed": seed.entropy, "batch_index": seed.spawn_key[0]}
           if isinstance(seed, np.random.SeedSequence) else {"seed": seed}),
        "transmitted": transmitted, "absorbed": n - transmitted,
        **attenuation_statistics(transmitted, n, optical_depth),
        "mean_free_path": mean_free_path,
        "runtime_seconds": time.perf_counter() - start,
    }


def attenuation_statistics(transmitted: int, n: int, optical_depth: float) -> dict:
    """Evaluate sampling statistics for the photons represented by the counts."""
    analytic = math.exp(-optical_depth)
    if n == 0:
        return {"transmission_fraction": None, "std_error": None,
                "analytic_transmission": analytic, "z_score": None}
    fraction = transmitted / n
    absorption = -math.expm1(-optical_depth)
    sigma = math.sqrt(analytic) * math.sqrt(absorption / n)
    return {
        "transmission_fraction": fraction,
        "std_error": math.sqrt(fraction * (1 - fraction) / n),
        "analytic_transmission": analytic,
        "z_score": (fraction - analytic) / sigma if sigma else 0.0,
    }


def run_matrix_stats(input_data: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    Perform statistical computations on a random 2D matrix using NumPy.

    Parameters:
        input_data (dict, optional): Dictionary containing job parameters.
            - "size" (int): Dimension of the NxN square matrix (default: 100).

    Returns:
        dict: Plain Python dictionary containing JSON-serializable results:
            - "shape": [N, N]
            - "mean": float
            - "std": float
            - "min": float
            - "max": float
            - "sum": float
    """
    if input_data is None:
        input_data = {}

    size = int(input_data.get("size", 100))
    if size <= 0:
        raise ValueError("Matrix size must be a positive integer.")

    # Generate a random matrix of uniform distribution [0.0, 1.0)
    matrix = np.random.rand(size, size)

    return {
        "shape": list(matrix.shape),
        "mean": round(float(np.mean(matrix)), 6),
        "std": round(float(np.std(matrix)), 6),
        "min": round(float(np.min(matrix)), 6),
        "max": round(float(np.max(matrix)), 6),
        "sum": round(float(np.sum(matrix)), 6),
    }


def run_matrix_multiply(input_data: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    Perform matrix multiplication on two random NxN matrices using NumPy.

    Parameters:
        input_data (dict, optional): Dictionary containing job parameters.
            - "size" (int): Dimension of the NxN square matrices (default: 100).

    Returns:
        dict: Plain Python dictionary containing JSON-serializable results:
            - "shape": [N, N]
            - "mean": float
            - "std": float
            - "min": float
            - "max": float
    """
    if input_data is None:
        input_data = {}

    size = int(input_data.get("size", 100))
    if size <= 0:
        raise ValueError("Matrix size must be a positive integer.")

    # Generate two random NxN matrices
    matrix_a = np.random.rand(size, size)
    matrix_b = np.random.rand(size, size)

    # Multiply the two matrices
    result = np.matmul(matrix_a, matrix_b)

    return {
        "shape": list(result.shape),
        "mean": round(float(np.mean(result)), 6),
        "std": round(float(np.std(result)), 6),
        "min": round(float(np.min(result)), 6),
        "max": round(float(np.max(result)), 6),
    }


def run_data_stats(input_data: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    Perform 1D dataset statistical computations using NumPy.

    Parameters:
        input_data (dict, optional): Dictionary containing job parameters.
            - "size" (int): Number of elements in the 1D dataset (default: 1000).

    Returns:
        dict: Plain Python dictionary containing JSON-serializable results:
            - "size": int
            - "mean": float
            - "std": float
            - "min": float
            - "max": float
            - "sum": float
            - "median": float
    """
    if input_data is None:
        input_data = {}

    size = int(input_data.get("size", 1000))
    if size <= 0:
        raise ValueError("Data size must be a positive integer.")

    # Generate a random 1D dataset
    data = np.random.rand(size)

    return {
        "size": int(data.size),
        "mean": round(float(np.mean(data)), 6),
        "std": round(float(np.std(data)), 6),
        "min": round(float(np.min(data)), 6),
        "max": round(float(np.max(data)), 6),
        "sum": round(float(np.sum(data)), 6),
        "median": round(float(np.median(data)), 6),
    }


DISPATCH_TABLE: dict[str, Callable[[dict[str, Any] | None], dict[str, Any]]] = {
    "monte_carlo_attenuation": monte_carlo_attenuation,
    "matrix_stats": run_matrix_stats,
    "matrix_multiply": run_matrix_multiply,
    "data_stats": run_data_stats,
}


def dispatch_job(job_type: str, input_data: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    Dispatch a compute job to the appropriate workload function.

    Parameters:
        job_type (str): The identifier of the computation workload to run.
        input_data (dict, optional): Parameters passed to the workload.

    Returns:
        dict: Plain Python dictionary containing JSON-serializable computation results.

    Raises:
        ValueError: If job_type is unsupported.
    """
    job_handler = DISPATCH_TABLE.get(job_type)
    if job_handler is None:
        raise ValueError(f"Unsupported job type: {job_type}")

    return job_handler(input_data)

