"""Validate 1/sqrt(N) Monte Carlo error convergence against Beer-Lambert theory."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from app.compute import monte_carlo_attenuation

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "validation" / "results" / "error-scaling.json"
DEFAULT_PNG = ROOT / "docs" / "validation" / "error-scaling.png"
DEFAULT_NS = [1_000, 3_000, 10_000, 30_000, 100_000, 300_000, 1_000_000]


def fit_loglog_slope(ns: list[int], sigmas: list[float]) -> tuple[float, float]:
    """Fit log10(sigma) = slope * log10(N) + intercept via ordinary least squares."""
    if len(ns) < 2 or len(ns) != len(sigmas):
        raise ValueError("Need at least two matching (N, sigma) points to fit a slope.")
    if any(n <= 0 for n in ns) or any(not math.isfinite(s) or s <= 0 for s in sigmas):
        raise ValueError("All N and sigma values must be finite and positive.")
    x = np.log10(np.asarray(ns, dtype=float))
    y = np.log10(np.asarray(sigmas, dtype=float))
    slope, intercept = np.polyfit(x, y, 1)
    return float(slope), float(intercept)


def run_error_scaling(
    ns: list[int] = DEFAULT_NS,
    repeats: int = 200,
    thickness: float = 2.0,
    mu: float = 0.5,
    root_seed: int = 202609,
) -> dict:
    if repeats < 2:
        raise ValueError("repeats must be at least 2 to compute sample standard deviation.")
    analytic_p = math.exp(-mu * thickness)
    points = []
    for n_idx, n_photons in enumerate(ns):
        fractions = []
        for r in range(repeats):
            batch_index = n_idx * repeats + r
            res = monte_carlo_attenuation(
                {
                    "n_photons": int(n_photons),
                    "thickness": float(thickness),
                    "mu": float(mu),
                    "root_seed": int(root_seed),
                    "batch_index": int(batch_index),
                }
            )
            fractions.append(float(res["transmission_fraction"]))
        arr = np.asarray(fractions, dtype=float)
        empirical_std = float(np.std(arr, ddof=1))
        theoretical_std = math.sqrt(analytic_p * (1.0 - analytic_p) / n_photons)
        points.append(
            {
                "n_photons": int(n_photons),
                "repeats": int(repeats),
                "mean_transmission": float(np.mean(arr)),
                "empirical_std": empirical_std,
                "theoretical_std": theoretical_std,
                "analytic_transmission": analytic_p,
            }
        )

    slope, intercept = fit_loglog_slope(
        [p["n_photons"] for p in points],
        [p["empirical_std"] for p in points],
    )
    return {
        "experiment": "error_scaling",
        "params": {
            "ns": [int(n) for n in ns],
            "repeats": int(repeats),
            "thickness": float(thickness),
            "mu": float(mu),
            "root_seed": int(root_seed),
            "analytic_transmission": analytic_p,
        },
        "fit": {
            "slope": slope,
            "intercept": intercept,
            "expected_slope": -0.5,
        },
        "points": points,
    }


def render_plot(report: dict, output_path: Path = DEFAULT_PNG) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    points = report["points"]
    ns = np.asarray([p["n_photons"] for p in points], dtype=float)
    emp = np.asarray([p["empirical_std"] for p in points], dtype=float)
    theo = np.asarray([p["theoretical_std"] for p in points], dtype=float)
    slope = report["fit"]["slope"]
    intercept = report["fit"]["intercept"]
    repeats = report["params"]["repeats"]
    mu = report["params"]["mu"]
    thickness = report["params"]["thickness"]

    n_line = np.geomspace(ns.min(), ns.max(), 200)
    fit_line = (10.0**intercept) * (n_line**slope)

    fig, ax = plt.subplots(figsize=(7.4, 4.8), dpi=160)
    ax.loglog(ns, theo, "--", color="#5b5ce6", linewidth=2.0, label=r"Theory $\sqrt{p(1-p)/N}$ (slope = $-0.500$)")
    ax.loglog(n_line, fit_line, "-", color="#0f766e", linewidth=1.6, alpha=0.85, label=f"OLS log-log fit (slope = {slope:.4f})")
    ax.loglog(ns, emp, "o", color="#0d9488", markersize=7, markeredgecolor="white", markeredgewidth=0.8, label=f"Empirical std of $\\hat{{p}}$ (R = {repeats} seeds)")

    ax.set_title(f"Monte Carlo Error Scaling ($\\mu$ = {mu} cm$^{{-1}}$, x = {thickness} cm)", fontsize=12, fontweight="bold")
    ax.set_xlabel("Photons per run, N (log scale)")
    ax.set_ylabel("Standard deviation of simulated transmission $\\hat{p}$ (log scale)")
    ax.grid(True, which="both", linestyle=":", alpha=0.45)
    ax.legend(frameon=True, fontsize=9)
    fig.tight_layout()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=160)
    plt.close(fig)
    return output_path


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-json", type=Path, default=None, help="Regenerate plot from an existing JSON report")
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--png-out", type=Path, default=DEFAULT_PNG)
    parser.add_argument("--repeats", type=int, default=200)
    parser.add_argument("--root-seed", type=int, default=202609)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.from_json is not None:
        report = json.loads(args.from_json.read_text(encoding="utf-8"))
    else:
        report = run_error_scaling(repeats=args.repeats, root_seed=args.root_seed)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    render_plot(report, args.png_out)
    print(f"slope={report['fit']['slope']:.4f} (expected -0.5000) | png={args.png_out}")


if __name__ == "__main__":
    main()
