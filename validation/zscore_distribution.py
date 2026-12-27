"""Validate that Monte Carlo z-scores follow the standard normal N(0, 1) distribution."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from app.compute import monte_carlo_attenuation

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "validation" / "results" / "zscore-distribution.json"
DEFAULT_PNG = ROOT / "docs" / "validation" / "zscore-distribution.png"


def summarize_zscores(z_scores: list[float]) -> dict:
    if len(z_scores) < 2:
        raise ValueError("Need at least two z-scores to summarize distribution.")
    arr = np.asarray(z_scores, dtype=float)
    if not np.all(np.isfinite(arr)):
        raise ValueError("All z-scores must be finite.")
    abs_z = np.abs(arr)
    n = len(arr)
    return {
        "count": int(n),
        "mean": float(np.mean(arr)),
        "std": float(np.std(arr, ddof=1)),
        "min": float(np.min(arr)),
        "max": float(np.max(arr)),
        "max_abs": float(np.max(abs_z)),
        "within_1sigma": int(np.count_nonzero(abs_z <= 1.0)),
        "within_2sigma": int(np.count_nonzero(abs_z <= 2.0)),
        "within_3sigma": int(np.count_nonzero(abs_z <= 3.0)),
        "outside_4sigma": int(np.count_nonzero(abs_z > 4.0)),
        "within_1sigma_pct": round(100.0 * float(np.count_nonzero(abs_z <= 1.0)) / n, 2),
        "within_2sigma_pct": round(100.0 * float(np.count_nonzero(abs_z <= 2.0)) / n, 2),
    }


def run_zscore_distribution(
    n_photons: int = 100_000,
    repeats: int = 1_000,
    thickness: float = 2.0,
    mu: float = 0.5,
    root_seed: int = 202610,
) -> dict:
    z_scores = []
    for batch_index in range(repeats):
        res = monte_carlo_attenuation(
            {
                "n_photons": int(n_photons),
                "thickness": float(thickness),
                "mu": float(mu),
                "root_seed": int(root_seed),
                "batch_index": int(batch_index),
            }
        )
        z_scores.append(float(res["z_score"]))

    return {
        "experiment": "zscore_distribution",
        "params": {
            "n_photons": int(n_photons),
            "repeats": int(repeats),
            "thickness": float(thickness),
            "mu": float(mu),
            "root_seed": int(root_seed),
            "analytic_transmission": math.exp(-mu * thickness),
        },
        "summary": summarize_zscores(z_scores),
        "z_scores": z_scores,
    }


def render_plot(report: dict, output_path: Path = DEFAULT_PNG) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    z_scores = np.asarray(report["z_scores"], dtype=float)
    s = report["summary"]
    p = report["params"]

    x = np.linspace(-4.2, 4.2, 400)
    pdf = (1.0 / math.sqrt(2.0 * math.pi)) * np.exp(-0.5 * x * x)

    fig, ax = plt.subplots(figsize=(7.4, 4.8), dpi=160)
    ax.hist(
        z_scores,
        bins=32,
        density=True,
        color="#0d9488",
        alpha=0.55,
        edgecolor="#0f766e",
        linewidth=0.7,
        label=f"Simulated z-scores (R = {s['count']:,})",
    )
    ax.plot(x, pdf, "--", color="#4f46e5", linewidth=2.2, label="Standard normal N(0, 1)")

    stats_text = (
        f"mean = {s['mean']:+.4f}\n"
        f"std  = {s['std']:.4f}\n"
        f"|z| <= 1: {s['within_1sigma_pct']:.1f}% (68.3%)\n"
        f"|z| <= 2: {s['within_2sigma_pct']:.1f}% (95.4%)\n"
        f"max |z| = {s['max_abs']:.2f}"
    )
    ax.text(
        0.97,
        0.95,
        stats_text,
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=8.5,
        family="monospace",
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "white", "edgecolor": "#cbd5e1", "alpha": 0.92},
    )

    ax.set_title(
        f"Monte Carlo z-score Distribution (N = {p['n_photons']:,}, $\\mu$ = {p['mu']}, x = {p['thickness']} cm)",
        fontsize=11.5,
        fontweight="bold",
    )
    ax.set_xlabel("z-score = ($\\hat{p} - p$) / $\\sigma_{\\mathrm{analytic}}$")
    ax.set_ylabel("Probability density")
    ax.set_xlim(-4.2, 4.2)
    ax.grid(True, linestyle=":", alpha=0.45)
    ax.legend(loc="upper left", frameon=True, fontsize=9)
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
    parser.add_argument("--n-photons", type=int, default=100_000)
    parser.add_argument("--repeats", type=int, default=1_000)
    parser.add_argument("--root-seed", type=int, default=202610)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.from_json is not None:
        report = json.loads(args.from_json.read_text(encoding="utf-8"))
    else:
        report = run_zscore_distribution(
            n_photons=args.n_photons,
            repeats=args.repeats,
            root_seed=args.root_seed,
        )
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    render_plot(report, args.png_out)
    s = report["summary"]
    print(f"mean={s['mean']:+.4f} std={s['std']:.4f} max_abs={s['max_abs']:.2f} | png={args.png_out}")


if __name__ == "__main__":
    main()
