"""Measure fixed-size campaigns in a dedicated, temporary Docker Compose project."""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import Request, urlopen
import uuid

ROOT = Path(__file__).resolve().parents[1]
THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


def command(*args, env=None, timeout=180):
    return subprocess.run(args, cwd=ROOT, env=env, check=True, text=True,
                          stdout=subprocess.PIPE, timeout=timeout).stdout.strip()


def hardware():
    system = platform.system()
    if system == "Windows":
        probe = (
            "$ErrorActionPreference='Stop'; $cpu = Get-CimInstance Win32_Processor; "
            "@{cpu_model=(@($cpu.Name) -join ', '); "
            "physical_cores=($cpu | Measure-Object NumberOfCores -Sum).Sum; "
            "ram_bytes=(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory} | ConvertTo-Json"
        )
        host = json.loads(command("powershell.exe", "-NoProfile", "-Command", probe))
    elif system == "Darwin":
        def sysctl(key):
            return command("sysctl", "-n", key)
        host = dict(cpu_model=sysctl("machdep.cpu.brand_string"), physical_cores=int(sysctl("hw.physicalcpu")),
                    ram_bytes=int(sysctl("hw.memsize")))
    else:
        env = dict(os.environ, LC_ALL="C")
        cpu = {k.strip(): v.strip() for k, v in
               (line.split(":", 1) for line in command("lscpu", env=env).splitlines() if ":" in line)}
        pairs = command("lscpu", "-p=socket,core", env=env).splitlines()
        host = dict(cpu_model=cpu["Model name"], physical_cores=len({p for p in pairs if not p.startswith("#")}),
                    ram_bytes=os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    host.update(os=platform.platform(), logical_cores=os.cpu_count())
    limits = command("docker", "info", "--format", "{{.NCPU}} {{.MemTotal}}").split()
    return {"host": host, "docker": {"cpus": int(limits[0]), "memory_bytes": int(limits[1])}}


def request(url, body=None, timeout=30):
    data = json.dumps(body).encode() if body is not None else None
    with urlopen(Request(url, data=data, headers={"Content-Type": "application/json"}), timeout=timeout) as resp:
        return json.load(resp)


def check_replicas(ids, expected):
    if len(set(ids)) != expected or len(ids) != expected:
        raise RuntimeError(f"Expected {expected} running workers, found {len(ids)}")


def worker_ids(compose, count):
    ids = sorted(compose("ps", "-q", "--status", "running", "worker").splitlines())
    check_replicas(ids, count)
    return ids


def wait_ready(compose, url, count):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        ids = compose("ps", "-q", "--status", "running", "worker").splitlines()
        if len(ids) == count:
            # The startup log is emitted after worker imports and initialization.
            logs = compose("logs", "--no-color", "worker")
            if all(any(line.startswith(f"worker-{i} ") and "Worker started." in line
                       for line in logs.splitlines()) for i in range(1, count + 1)):
                try:
                    request(url + "/health/db", timeout=3)
                    request(url + "/health/redis", timeout=3)
                    return sorted(ids)
                except (URLError, TimeoutError):
                    pass
        time.sleep(0.5)
    raise TimeoutError(f"API and {count} workers did not become ready")


def run_campaign(url, payload, poll, timeout, expected=None):
    start = time.perf_counter()
    created = request(url + "/campaigns", payload, timeout=min(30, timeout))
    campaign_id = created["id"]
    while True:
        remaining = timeout - (time.perf_counter() - start)
        if remaining <= 0:
            raise TimeoutError(f"Campaign {campaign_id} exceeded {timeout}s")
        campaign = request(f"{url}/campaigns/{campaign_id}?include_jobs=true", timeout=min(30, remaining))
        elapsed = time.perf_counter() - start
        if elapsed > timeout:
            raise TimeoutError(f"Campaign {campaign_id} exceeded {timeout}s")
        if campaign["status"] == "failed":
            raise RuntimeError(f"Campaign {campaign_id} failed")
        if campaign["status"] == "completed":
            break
        time.sleep(min(poll, timeout - elapsed))

    counts = {key: campaign["aggregate"][key] for key in ("transmitted", "absorbed")}
    if (campaign["partial"] or len(campaign["jobs"]) != payload["n_batches"]
            or sum(counts.values()) != payload["total_photons"] or expected is not None and counts != expected):
        raise ValueError(f"Campaign {campaign_id} has inconsistent counts or progress")
    jobs = []
    for entry in campaign["jobs"]:
        job = request(f"{url}/jobs/{entry['id']}")
        jobs.append({key: job[key] for key in ("id", "created_at", "started_at", "completed_at")}
                    | {"runtime_seconds": job["result"]["runtime_seconds"]})
    last = max((j["completed_at"] for j in jobs), key=datetime.fromisoformat)
    return dict(campaign_id=campaign_id, elapsed_seconds=elapsed, counts=counts,
                last_job_completed_at=last, jobs=jobs)


def measure_group(compose, url, count, args, payload, report):
    ids = wait_ready(compose, url, count)
    for iteration in range(args.repeats + 1):
        sample = run_campaign(url, payload, args.poll, args.timeout, report.get("expected_counts"))
        if worker_ids(compose, count) != ids:
            raise RuntimeError("Worker containers changed during measurement")
        report["expected_counts"] = sample["counts"]
        sample["workers"] = count
        sample["iteration"] = iteration
        report["warmups" if iteration == 0 else "samples"].append(sample)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4, 8])
    parser.add_argument("--batches", type=int, default=64)
    parser.add_argument("--total-photons", type=int, default=3_200_000_000)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--root-seed", type=int, default=42)
    parser.add_argument("--poll", type=float, default=0.2, help="Seconds between campaign status checks")
    parser.add_argument("--timeout", type=float, default=900, help="Deadline per campaign in seconds")
    parser.add_argument("--label", choices=["smoke", "calibration", "scaling"], default="scaling")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "benchmarks" / "results")
    a = parser.parse_args(argv)
    if not (all(n > 0 for n in a.workers) and len(set(a.workers)) == len(a.workers) and a.repeats >= 1
            and 1 <= a.batches <= 1000 and a.batches <= a.total_photons <= a.batches * 50_000_000
            and 0 <= a.root_seed < 2**64 and all(math.isfinite(v) and v > 0 for v in (a.poll, a.timeout))):
        parser.error("Invalid worker counts, campaign sizes, seed, repeats or timing options")
    return a


def main(argv=None):
    args = parse_args(argv)
    project = "cg-scaling-" + uuid.uuid4().hex[:12]
    env = dict(os.environ, COMPUTEGRID_API_PORT="127.0.0.1:0")
    def compose(*parts):
        return command("docker", "compose", "-p", project, *parts, env=env, timeout=600)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / f"scaling-{stamp}.json"
    payload = dict(total_photons=args.total_photons, n_batches=args.batches, root_seed=args.root_seed,
                   params={"mu": 0.5, "thickness": 2.0})
    report = dict(label=args.label, utc=stamp, argv=sys.argv[1:] if argv is None else argv,
                  settings=vars(args) | {"output_dir": str(args.output_dir.name)}, campaign=payload,
                  thread_limits=dict.fromkeys(THREADS, 1), warmups=[], samples=[], status="incomplete")
    try:
        report["hardware"] = hardware()
        for i, count in enumerate(args.workers):
            if i == 0:
                compose("up", "--build", "-d", "--scale", f"worker={count}")
            else:
                compose("up", "-d", "--no-deps", "--scale", f"worker={count}", "worker")
            port = compose("port", "api", "8000").splitlines()[0].rsplit(":", 1)[1]
            measure_group(compose, f"http://127.0.0.1:{port}", count, args, payload, report)
        report["status"] = "complete"
    except Exception as exc:
        report["error"] = str(exc)
        raise
    finally:
        path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        print(path, flush=True)
        compose("down", "--volumes", "--rmi", "local")


if __name__ == "__main__":
    main()
