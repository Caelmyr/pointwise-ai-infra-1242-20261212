"""Shared test fixtures."""

import random

from gatelen.diagnostics import demo_payload
from gatelen.workbench import DEFAULT_DOORS, Workbench

BASELINE = 40
EVENT = 120
DOORS = DEFAULT_DOORS


def run(payload, decision="door-permit", doors=DOORS, baseline=None):
    return Workbench(doors=doors, baseline=baseline).execute(payload, decision)


def payload(samples=None, events=None, reviews=None):
    return {
        "samples": list(samples or ()),
        "events": list(events or ()),
        "reviews": list(reviews or ()),
    }


def jitter_payload(review_d2=False):
    return demo_payload(review_d2=review_d2)


def all_orders(upload, limit=48):
    """Deterministic sample orderings of *upload*, bounded to *limit* cases.

    Full reversal, every rotation and a seeded shuffle cover order-dependent
    bugs without enumerating the factorial space.
    """
    samples = list(upload["samples"])
    events = list(upload["events"])
    reviews = list(upload["reviews"])
    n = len(samples)

    orders = [list(range(n)), list(reversed(range(n)))]
    orders += [list(range(k, n)) + list(range(k)) for k in range(1, n)]
    rng = random.Random(1234)
    while len(orders) < limit:
        order = list(range(n))
        rng.shuffle(order)
        orders.append(order)

    for order in orders[:limit]:
        yield payload(
            [samples[i] for i in order],
            list(reversed(events)),
            reviews,
        )


def decision(result):
    """The part of a result that outliers must not affect: commands + evidence."""
    return {
        "actions": {door: entry["action"] for door, entry in result["doors"].items()},
        "evidence": {door: entry["evidence"] for door, entry in result["doors"].items()},
        "release": result["release"]["actions"] if result["release"] else None,
    }


def signature(result):
    return {
        "state_digest": result["state_digest"],
        "permit_id": result["permit"]["permit_id"],
        "actions": {door: entry["action"] for door, entry in result["doors"].items()},
        "evidence": {door: entry["evidence"] for door, entry in result["doors"].items()},
    }
