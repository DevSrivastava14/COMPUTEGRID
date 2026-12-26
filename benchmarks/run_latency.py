"""Measure single-worker queue-wait and total job latency in a temporary Docker Compose stack."""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sys
import time
import uuid

from benchmarks.run_scaling import (
    ROOT,
    command,
    hardware,
    request,
    wait_ready,
    worker_ids,
)

TINY_JOB_PAYLOAD = {
    "job_type": "monte_carlo_attenuation",
    "input_data": {
        "n_photons": 1_000,
        "thickness": 2.0,
        "mu": 0.5,
        "seed": 42,
    },
}


def percentile(values: list[float], p: float) -> float:
    """Linear-interpolated percentile (0 <= p <= 100) using stdlib only."""
    if not values:
        raise ValueError("Cannot compute percentile of empty sequence")
    if not (0.0 <= p <= 100.0):
        raise ValueError(f"Percentile must be in [0, 100], got {p}")
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    pos = (len(ordered) - 1) * (p / 100.0)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return float(ordered[lo])
    frac = pos - lo
    return float(ordered[lo] + (ordered[hi] - ordered[lo]) * frac)


def _metric_summary_ms(values_seconds: list[float]) -> dict[str, float]:
    ms = [v * 1000.0 for v in values_seconds]
    return {
        "p50": round(percentile(ms, 50), 3),
        "p95": round(percentile(ms, 95), 3),
        "p99": round(percentile(ms, 99), 3),
        "mean": round(sum(ms) / len(ms), 3),
        "min": round(min(ms), 3),
        "max": round(max(ms), 3),
    }


def summarize_samples(samples: list[dict]) -> dict:
    if not samples:
        raise ValueError("Cannot summarize empty samples")
    return {
        "count": len(samples),
        "queue_wait_ms": _metric_summary_ms([s["queue_wait_seconds"] for s in samples]),
        "server_total_ms": _metric_summary_ms([s["server_total_seconds"] for s in samples]),
        "client_total_ms": _metric_summary_ms([s["client_total_seconds"] for s in samples]),
        "compute_ms": _metric_summary_ms([s["compute_seconds"] for s in samples]),
    }


def _extract_sample(job: dict, index: int, client_total_seconds: float) -> dict:
    created = datetime.fromisoformat(job["created_at"])
    started = datetime.fromisoformat(job["started_at"])
    completed = datetime.fromisoformat(job["completed_at"])
    return {
        "index": index,
        "job_id": job["id"],
        "created_at": job["created_at"],
        "started_at": job["started_at"],
        "completed_at": job["completed_at"],
        "queue_wait_seconds": (started - created).total_seconds(),
        "server_total_seconds": (completed - created).total_seconds(),
        "client_total_seconds": client_total_seconds,
        "compute_seconds": float(job["result"]["runtime_seconds"]),
    }


def run_latency_series(
    url: str,
    n_jobs: int,
    interval: float,
    poll: float,
    timeout: float,
    payload: dict | None = None,
) -> list[dict]:
    """Submit n_jobs spaced by interval seconds and poll until all complete."""
    body = TINY_JOB_PAYLOAD if payload is None else payload
    in_flight: dict[int, dict] = {}
    completed_samples: list[dict] = []
    submitted = 0
    schedule_start = time.perf_counter()

    while submitted < n_jobs or in_flight:
        now = time.perf_counter()
        if submitted < n_jobs and now >= schedule_start + submitted * interval:
            submit_time = time.perf_counter()
            created = request(f"{url}/jobs", body, timeout=min(30.0, timeout))
            in_flight[created["id"]] = {
                "index": submitted,
                "submitted_at": submit_time,
            }
            submitted += 1

        for job_id in list(in_flight):
            info = in_flight[job_id]
            job = request(f"{url}/jobs/{job_id}", timeout=min(30.0, timeout))
            elapsed = time.perf_counter() - info["submitted_at"]
            status = job["status"]
            if status == "failed":
                raise RuntimeError(f"Job {job_id} failed: {job.get('error_message')}")
            if status == "completed":
                completed_samples.append(_extract_sample(job, info["index"], elapsed))
                del in_flight[job_id]
            elif elapsed > timeout:
                raise TimeoutError(f"Job {job_id} exceeded {timeout}s timeout")

        if submitted < n_jobs or in_flight:
            sleep_for = poll
            if submitted < n_jobs:
                until_next = (schedule_start + submitted * interval) - time.perf_counter()
                sleep_for = min(sleep_for, max(0.0, until_next))
            if sleep_for > 0:
                time.sleep(sleep_for)

    completed_samples.sort(key=lambda s: s["index"])
    return completed_samples


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", choices=["baseline", "after"], required=True)
    parser.add_argument("--jobs", type=int, default=200)
    parser.add_argument("--warmups", type=int, default=3)
    parser.add_argument("--interval", type=float, default=0.5, help="Seconds between job submissions")
    parser.add_argument("--poll", type=float, default=0.02, help="Seconds between status polls")
    parser.add_argument("--timeout", type=float, default=30.0, help="Deadline per job in seconds")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "benchmarks" / "results")
    a = parser.parse_args(argv)
    if not (
        a.jobs >= 1
        and a.warmups >= 0
        and math.isfinite(a.interval) and a.interval >= 0
        and math.isfinite(a.poll) and a.poll > 0
        and math.isfinite(a.timeout) and a.timeout > 0
    ):
        parser.error("Invalid jobs, warmups, interval, poll, or timeout options")
    return a


def main(argv=None):
    args = parse_args(argv)
    project = "cg-latency-" + uuid.uuid4().hex[:12]
    env = dict(os.environ, COMPUTEGRID_API_PORT="127.0.0.1:0")

    def compose(*parts):
        return command("docker", "compose", "-p", project, *parts, env=env, timeout=600)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / f"latency-{args.label}-{stamp}.json"
    report = {
        "label": args.label,
        "utc": stamp,
        "argv": sys.argv[1:] if argv is None else argv,
        "settings": {
            "label": args.label,
            "jobs": args.jobs,
            "warmups": args.warmups,
            "interval": args.interval,
            "poll": args.poll,
            "timeout": args.timeout,
            "workers": 1,
            "output_dir": str(args.output_dir.name),
        },
        "job_payload": TINY_JOB_PAYLOAD,
        "warmups": [],
        "samples": [],
        "summary": None,
        "status": "incomplete",
    }

    stack_started = False
    try:
        report["hardware"] = hardware()
        stack_started = True
        compose("up", "--build", "-d", "--scale", "worker=1")
        port = compose("port", "api", "8000").splitlines()[0].rsplit(":", 1)[1]
        url = f"http://127.0.0.1:{port}"
        ids = wait_ready(compose, url, 1)

        if args.warmups > 0:
            report["warmups"] = run_latency_series(
                url, args.warmups, interval=0.1, poll=args.poll, timeout=args.timeout
            )
            if worker_ids(compose, 1) != ids:
                raise RuntimeError("Worker container changed during warmup")

        samples = run_latency_series(
            url, args.jobs, interval=args.interval, poll=args.poll, timeout=args.timeout
        )
        if worker_ids(compose, 1) != ids:
            raise RuntimeError("Worker container changed during measurement")

        report["samples"] = samples
        report["summary"] = summarize_samples(samples)
        report["status"] = "complete"
    except Exception as exc:
        report["error"] = str(exc)
        raise
    finally:
        path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        print(path, flush=True)
        if report["summary"] is not None:
            print(json.dumps(report["summary"], indent=2), flush=True)
        if stack_started:
            compose("down", "--volumes", "--rmi", "local")


if __name__ == "__main__":
    main()
