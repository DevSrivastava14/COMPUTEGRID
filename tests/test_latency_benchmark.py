from unittest.mock import Mock

import pytest

from benchmarks import run_latency as bench


def test_percentile_interpolation():
    values = [10.0, 20.0, 30.0, 40.0, 50.0]
    assert bench.percentile(values, 0) == 10.0
    assert bench.percentile(values, 50) == 30.0
    assert bench.percentile(values, 95) == pytest.approx(48.0)
    assert bench.percentile(values, 100) == 50.0


def test_percentile_single_value():
    assert bench.percentile([42.5], 99) == 42.5


def test_percentile_invalid_inputs():
    with pytest.raises(ValueError):
        bench.percentile([], 50)
    with pytest.raises(ValueError):
        bench.percentile([1.0], 101)


def test_summarize_samples_reports_ms():
    samples = [
        {
            "queue_wait_seconds": 0.010,
            "server_total_seconds": 0.015,
            "client_total_seconds": 0.020,
            "compute_seconds": 0.002,
        },
        {
            "queue_wait_seconds": 0.030,
            "server_total_seconds": 0.035,
            "client_total_seconds": 0.040,
            "compute_seconds": 0.004,
        },
    ]
    summary = bench.summarize_samples(samples)
    assert summary["count"] == 2
    assert summary["queue_wait_ms"]["p50"] == 20.0
    assert summary["queue_wait_ms"]["min"] == 10.0
    assert summary["queue_wait_ms"]["max"] == 30.0
    assert summary["client_total_ms"]["mean"] == 30.0
    assert summary["compute_ms"]["p50"] == 3.0


def test_run_latency_series_collects_ordered_samples(monkeypatch):
    responses = [
        {"id": 10},
        {
            "id": 10,
            "status": "completed",
            "created_at": "2026-12-26T10:00:00.000000+00:00",
            "started_at": "2026-12-26T10:00:00.100000+00:00",
            "completed_at": "2026-12-26T10:00:00.105000+00:00",
            "result": {"runtime_seconds": 0.002},
        },
        {"id": 11},
        {
            "id": 11,
            "status": "completed",
            "created_at": "2026-12-26T10:00:00.500000+00:00",
            "started_at": "2026-12-26T10:00:00.520000+00:00",
            "completed_at": "2026-12-26T10:00:00.525000+00:00",
            "result": {"runtime_seconds": 0.003},
        },
    ]
    monkeypatch.setattr(bench, "request", Mock(side_effect=responses))
    monkeypatch.setattr(bench.time, "sleep", Mock())
    # perf_counter calls: schedule_start, loop1 now, submit1, poll1, sleep check, loop2 now, submit2, poll2
    monkeypatch.setattr(
        bench.time,
        "perf_counter",
        Mock(side_effect=[0.0, 0.0, 0.0, 0.11, 0.11, 0.5, 0.5, 0.53]),
    )

    samples = bench.run_latency_series("http://example", n_jobs=2, interval=0.5, poll=0.02, timeout=5.0)
    assert [s["job_id"] for s in samples] == [10, 11]
    assert samples[0]["queue_wait_seconds"] == pytest.approx(0.1)
    assert samples[1]["queue_wait_seconds"] == pytest.approx(0.02)
    assert samples[0]["client_total_seconds"] == pytest.approx(0.11)


def test_run_latency_series_raises_on_failed_job(monkeypatch):
    monkeypatch.setattr(
        bench,
        "request",
        Mock(side_effect=[{"id": 1}, {"id": 1, "status": "failed", "error_message": "boom"}]),
    )
    monkeypatch.setattr(bench.time, "sleep", Mock())
    with pytest.raises(RuntimeError, match="Job 1 failed"):
        bench.run_latency_series("http://example", n_jobs=1, interval=0.5, poll=0.02, timeout=5.0)


def test_run_latency_series_raises_on_timeout(monkeypatch):
    monkeypatch.setattr(
        bench,
        "request",
        Mock(side_effect=[{"id": 2}, {"id": 2, "status": "queued"}]),
    )
    monkeypatch.setattr(bench.time, "perf_counter", Mock(side_effect=[0.0, 0.0, 0.0, 6.0]))
    monkeypatch.setattr(bench.time, "sleep", Mock())
    with pytest.raises(TimeoutError, match="Job 2 exceeded"):
        bench.run_latency_series("http://example", n_jobs=1, interval=0.5, poll=0.02, timeout=5.0)


def test_parse_args_defaults():
    args = bench.parse_args(["--label", "baseline"])
    assert args.label == "baseline"
    assert args.jobs == 200
    assert args.warmups == 3
    assert args.interval == 0.5
    assert args.poll == 0.02
    assert args.timeout == 30.0
