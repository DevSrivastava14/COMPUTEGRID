from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from benchmarks import run_scaling as bench


@pytest.mark.parametrize("workers", [[], ["abc", "abc"], ["abc", "def"]])
def test_replica_mismatch(workers):
    with pytest.raises(RuntimeError):
        bench.check_replicas(workers, 1)


def test_warmup_is_excluded(monkeypatch):
    monkeypatch.setattr(bench, "wait_ready", lambda *args: ["abc"])
    monkeypatch.setattr(bench, "worker_ids", lambda *args: ["abc"])
    run = Mock(side_effect=[{"counts": {"transmitted": 10}, "elapsed_seconds": t} for t in [99, 2, 3]])
    monkeypatch.setattr(bench, "run_campaign", run)
    report = {"warmups": [], "samples": []}
    bench.measure_group(None, "url", 1, SimpleNamespace(repeats=2, poll=.2, timeout=5), {}, report)
    assert [s["elapsed_seconds"] for s in report["warmups"]] == [99]
    assert [s["elapsed_seconds"] for s in report["samples"]] == [2, 3]
    assert run.call_args.args[-1] == {"transmitted": 10}


@pytest.mark.parametrize("state,expected,error", [
    ("failed", None, RuntimeError), ("completed", None, ValueError),
    ("completed", {"transmitted": 1, "absorbed": 0}, ValueError),
])
def test_failed_or_inconsistent_campaign(monkeypatch, state, expected, error):
    total = 2 if expected is None else 1
    status = dict(status=state, partial=False, jobs=[{"id": 1}], aggregate={"transmitted": 0, "absorbed": 1})
    monkeypatch.setattr(bench, "request", Mock(side_effect=[{"id": 3}, status]))
    with pytest.raises(error):
        bench.run_campaign("url", {"total_photons": total, "n_batches": 1}, .2, 10, expected)


def test_stalled_campaign_times_out(monkeypatch):
    monkeypatch.setattr(bench, "request", Mock(side_effect=[{"id": 4}, {"status": "running"}]))
    monkeypatch.setattr(bench.time, "perf_counter", Mock(side_effect=[0, 0, .1, 2]))
    monkeypatch.setattr(bench.time, "sleep", Mock())
    with pytest.raises(TimeoutError, match="Campaign 4"):
        bench.run_campaign("url", {}, .1, 1)


def test_default_experiment():
    args = bench.parse_args([])
    assert args.workers == [1, 2, 4, 8]
    assert (args.batches, args.repeats, args.root_seed) == (64, 3, 42)
