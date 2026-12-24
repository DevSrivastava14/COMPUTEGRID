"""Summarize completed run_scaling.py output and render its two scaling figures."""
import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
from statistics import median

DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "validation"


@dataclass(frozen=True)
class ScalingRow:
    workers: int
    seconds: float
    minimum: float
    maximum: float
    speedup: float
    efficiency_pct: float


def summarize(report):
    if report["status"] != "complete" or report["label"] != "scaling":
        raise ValueError("A completed scaling experiment is required.")
    cfg = report["settings"]
    workers = cfg["workers"]
    repeats = cfg["repeats"]
    if 1 not in workers or len(set(workers)) != len(workers) or min(workers) < 1 or repeats < 1:
        raise ValueError("Expected positive, distinct worker counts including one worker.")
    counts = report["expected_counts"]
    if any(type(counts[k]) is not int or counts[k] < 0 for k in ("transmitted", "absorbed")) or (
        counts["transmitted"] + counts["absorbed"] != report["campaign"]["total_photons"]
    ):
        raise ValueError("Invalid reference photon counts.")

    times = {n: [] for n in workers}
    campaign_ids = set()
    for section, iterations in (("warmups", [0]), ("samples", range(1, repeats + 1))):
        expected = {(n, i) for n in workers for i in iterations}
        for sample in report[section]:
            n = sample["workers"]
            key = (n, sample["iteration"])
            if key not in expected or sample["campaign_id"] in campaign_ids:
                raise ValueError("Unexpected or duplicate campaign sample.")
            expected.remove(key)
            campaign_ids.add(sample["campaign_id"])
            jobs = sample["jobs"]
            if (sample["counts"] != counts or len(jobs) != report["campaign"]["n_batches"]
                    or len({j["id"] for j in jobs}) != len(jobs)
                    or any(not j["completed_at"] for j in jobs)):
                raise ValueError("Inconsistent photon counts or incomplete batch evidence.")
            elapsed = sample["elapsed_seconds"]
            if not math.isfinite(elapsed) or elapsed <= 0:
                raise ValueError("Invalid client elapsed time.")
            if section == "samples":
                times[n].append(elapsed)
        if expected:
            raise ValueError(f"Missing {section} for {sorted(expected)}.")

    baseline = median(times[1])
    rows = []
    for n in sorted(times):
        t = median(times[n])
        speedup = baseline / t
        rows.append(ScalingRow(n, t, min(times[n]), max(times[n]), speedup, 100 * speedup / n))
    return rows


def markdown_table(rows):
    lines = ["| Workers | Median (s) | Range (s) | Speedup | Efficiency |",
             "|---:|---:|---:|---:|---:|"]
    for r in rows:
        lines.append(f"| {r.workers} | {r.seconds:.2f} | {r.minimum:.2f}–{r.maximum:.2f} | "
                     f"{r.speedup:.2f}× | {r.efficiency_pct:.1f}% |")
    return "\n".join(lines)


def render(rows, output, campaign, repeats):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    output.mkdir(parents=True, exist_ok=True)
    workers = [r.workers for r in rows]
    for metric in ("speedup", "efficiency"):
        speed = metric == "speedup"
        values = [r.speedup if speed else r.efficiency_pct for r in rows]
        ideal = workers if speed else [100] * len(rows)
        fig, ax = plt.subplots(figsize=(7.4, 4.6), layout="constrained")
        ax.plot(workers, ideal, "--", color="#64748b", label="Ideal linear scaling")
        ax.plot(workers, values, "o-", color="#006e70", linewidth=2.4, label="Measured")
        for x, y in zip(workers, values):
            ax.annotate(f"{y:.2f}×" if speed else f"{y:.1f}%", (x, y),
                        xytext=(0, 9), textcoords="offset points", ha="center", color="#00474a")
        ax.set_title(f"End-to-end campaign {metric}", loc="left", weight="bold", fontsize=15)
        ax.set(xlabel="Worker processes", ylabel="Speedup relative to one worker (×)" if speed else "Efficiency (%)",
               xticks=workers, ylim=(0, max(max(values), max(ideal)) * 1.22))
        ax.margins(x=0.08)
        ax.grid(axis="y", alpha=0.2)
        ax.spines[["right", "top"]].set_visible(False)
        ax.legend(loc="lower right")
        fig.supxlabel(f"{campaign['total_photons']:,} photons  ·  {campaign['n_batches']} batches  ·  "
                      f"median of {repeats} measured runs", fontsize=9, color="#475569")
        fig.savefig(output / f"scaling-{metric}.png", dpi=180)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = json.loads(args.artifact.read_text(encoding="utf-8"))
    rows = summarize(report)
    render(rows, args.output_dir, report["campaign"], report["settings"]["repeats"])
    print(markdown_table(rows))


if __name__ == "__main__":
    main()
