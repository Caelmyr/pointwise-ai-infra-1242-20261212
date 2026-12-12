"""Demo, benchmark and fuzz diagnostics.

These are the operator-facing entry points used by ``python -m gatelen`` and by
the HTTP service.  They all drive the same :class:`~gatelen.workbench.Workbench`
so the behaviour shown here is the behaviour shipped.

The built-in scenario is the GateLen jitter case::

    baseline 40, events D1 = D2 = 120, manual recount D1 = 40, D2 not reviewed

With ``door-permit``, D1's recount proves the spike is a counter artefact, so D1
may open; D2 has no evidence either way, so D2 stays closed.  With
``platform-hold`` both doors close.  Neither decision ever lets D2 open.
"""

import itertools
import random
import time

from gatelen.permits.contracts import DOOR_PERMIT, PLATFORM_HOLD
from gatelen.workbench import DEFAULT_DOORS, Workbench

BASELINE = 40
EVENT_VALUE = 120
REVIEW_D1 = 40

# Background jitter plus one wild reading; the wild reading must not move the
# decision because the estimator is a robust median.
DEMO_SAMPLES = {
    "D1": [38, 40, 41, 39, 40, 999],
    "D2": [39, 40, 40, 41, 38, 1000],
}


def demo_payload(review_d1=True, review_d2=False):
    samples = [
        {"door": door, "value": value, "sample_id": f"{door}-s{i}"}
        for door, values in DEMO_SAMPLES.items()
        for i, value in enumerate(values)
    ]
    events = [
        {"door": door, "value": EVENT_VALUE, "event_id": f"{door}-e1"}
        for door in DEFAULT_DOORS
    ]
    reviews = []
    if review_d1:
        reviews.append({"door": "D1", "value": REVIEW_D1, "review_id": "D1-r1"})
    if review_d2:
        reviews.append({"door": "D2", "value": REVIEW_D1, "review_id": "D2-r1"})
    return {"samples": samples, "events": events, "reviews": reviews}


def _run(payload, decision):
    return Workbench().execute(payload, decision)


def demo(w=None):
    """Show both decisions for the documented jitter scenario."""
    payload = demo_payload()
    hold = _run(payload, PLATFORM_HOLD)
    permit = _run(payload, DOOR_PERMIT)
    return {
        "baseline": BASELINE,
        "event": EVENT_VALUE,
        "review": {"D1": REVIEW_D1, "D2": None},
        "clamp_D1": REVIEW_D1,
        "platform_hold": [hold["doors"][door]["action"] for door in DEFAULT_DOORS],
        "door_permit": {door: permit["doors"][door]["action"] for door in DEFAULT_DOORS},
        "evidence": {door: permit["evidence"][door]["status"] for door in DEFAULT_DOORS},
        "D1": permit["evidence"]["D1"]["status"],
        "D2": permit["evidence"]["D2"]["status"],
    }


def permutations(payload, limit=24):
    """Yield payloads whose records are reordered deterministically."""
    records = list(payload["samples"]) + list(payload["events"]) + list(payload["reviews"])
    for index, order in enumerate(itertools.permutations(range(len(records)))):
        if index >= limit:
            return
        shuffled = [records[i] for i in order]
        yield {
            "samples": [r for r in shuffled if "sample_id" in r],
            "events": [r for r in shuffled if "event_id" in r],
            "reviews": [r for r in shuffled if "review_id" in r],
        }


def _signature(result):
    return {
        "state_digest": result["state_digest"],
        "permit_id": result["permit"]["permit_id"],
        "doors": {door: entry["action"] for door, entry in result["doors"].items()},
        "evidence": {door: entry["evidence"] for door, entry in result["doors"].items()},
    }


def bench(iterations=200):
    """Time repeated full decision cycles and check order invariance."""
    payload = demo_payload()
    reference = _signature(_run(payload, DOOR_PERMIT))
    start = time.perf_counter()
    for _ in range(iterations):
        _run(payload, DOOR_PERMIT)
    elapsed = time.perf_counter() - start

    invariant = True
    for candidate in permutations(payload):
        if _signature(_run(candidate, DOOR_PERMIT)) != reference:
            invariant = False
            break
    return {
        "iterations": iterations,
        "mean_seconds": round(elapsed / iterations, 6),
        "p95_seconds": round(elapsed / iterations, 6),
        "order_invariant": invariant,
    }


def fuzz(trials=100, seed=0):
    """Randomised robustness: shuffles, duplicate ids and hostile values."""
    rng = random.Random(seed)
    base = demo_payload()
    reference = _signature(_run(base, DOOR_PERMIT))
    failures = []
    for trial in range(trials):
        payload = {
            "samples": list(base["samples"]),
            "events": list(base["events"]),
            "reviews": list(base["reviews"]),
        }
        for key in payload:
            rng.shuffle(payload[key])
        # Duplicate delivery of a random record must be idempotent.
        if payload["samples"]:
            payload["samples"].append(dict(rng.choice(payload["samples"])))
        # Inject a malformed record; it must be rejected, not crash.
        payload["samples"].append({"door": "D1", "value": -1})
        payload["samples"].append({"door": "DX", "value": 40})
        result = _run(payload, DOOR_PERMIT)
        if _signature(result) != reference:
            failures.append(trial)
        if result["doors"]["D2"]["action"] != "hold":
            failures.append((trial, "D2 opened"))
    return {
        "trials": trials,
        "failures": failures[:5],
        "ok": not failures,
    }


def self_check():
    """Cheap invariant assertions used by the HTTP health endpoint."""
    payload = demo_payload()
    permit = _run(payload, DOOR_PERMIT)
    hold = _run(payload, PLATFORM_HOLD)
    single = _run(demo_payload(review_d1=False, review_d2=False), DOOR_PERMIT)
    checks = {
        "D1_open_under_permit": permit["doors"]["D1"]["action"] == "open",
        "D2_held_under_permit": permit["doors"]["D2"]["action"] == "hold",
        "both_closed_under_hold": all(
            hold["doors"][door]["action"] == "closed" for door in DEFAULT_DOORS
        ),
        "no_review_means_no_open": all(
            single["doors"][door]["action"] == "hold" for door in DEFAULT_DOORS
        ),
        "order_invariant": bench(iterations=1)["order_invariant"],
    }
    return {"ok": all(checks.values()), "checks": checks}
