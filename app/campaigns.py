"""Photon accounting and progress for attenuation campaigns."""
from collections import Counter
from collections.abc import Iterable

from app.compute import attenuation_statistics


def split_photons(total: int, batches: int) -> list[int]:
    if type(batches) is not int or not 1 <= batches <= 1000:
        raise ValueError("n_batches must be an integer from 1 to 1000.")
    if type(total) is not int or not batches <= total <= batches * 50_000_000:
        raise ValueError("Each batch must contain between 1 and 50,000,000 photons.")
    base, extra = divmod(total, batches)
    return [base + (i < extra) for i in range(batches)]


def summarize_batches(rows: Iterable[tuple[str, dict | None]], optical_depth: float) -> dict:
    statuses = Counter()
    transmitted = absorbed = 0
    for status, result in rows:
        statuses[status] += 1
        if status == "completed":
            transmitted += result["transmitted"]
            absorbed += result["absorbed"]
    total = statuses.total()
    completed = statuses["completed"]
    if statuses["failed"]:
        status = "failed"
    elif completed == total:
        status = "completed"
    elif statuses["queued"] == total:
        status = "queued"
    else:
        status = "running"
    return {
        "status": status, "progress": {"completed": completed, "total": total},
        "partial": completed < total,
        "aggregate": {
            "transmitted": transmitted, "absorbed": absorbed,
            **attenuation_statistics(transmitted, transmitted + absorbed, optical_depth),
        },
    }
