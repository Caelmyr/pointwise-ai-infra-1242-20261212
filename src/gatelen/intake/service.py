"""Intake validation and normalisation.

Intake never decides what a reading *means*; it only enforces shape, type,
range and door membership.  Accepted records are emitted in a canonical order
so that one upload batch is written to the ledger deterministically.  Conflict
resolution for duplicate identifiers happens later, over the whole replayed
ledger, which keeps it independent of arrival order.
"""

from gatelen.intake.contracts import Event, Review, Sample
from gatelen.util import ValidationError, validate_count, validate_door, validate_id


def _record(raw):
    if not isinstance(raw, dict):
        raise ValidationError("record must be an object")
    return raw


def parse_sample(raw, doors):
    raw = _record(raw)
    door = validate_door(raw.get("door"), doors)
    value = validate_count(raw.get("value"))
    sample_id = validate_id(raw.get("sample_id"))
    return Sample(door=door, sample_id=sample_id, value=value)


def parse_event(raw, doors):
    raw = _record(raw)
    door = validate_door(raw.get("door"), doors)
    value = validate_count(raw.get("value"))
    event_id = validate_id(raw.get("event_id", raw.get("sample_id")))
    return Event(door=door, event_id=event_id, value=value)


def parse_review(raw, doors):
    raw = _record(raw)
    door = validate_door(raw.get("door"), doors)
    value = validate_count(raw.get("value"))
    review_id = validate_id(raw.get("review_id", raw.get("sample_id")))
    return Review(door=door, review_id=review_id, value=value)


def _normalise(items, parser, doors, label):
    if items is None:
        items = ()
    if not isinstance(items, (list, tuple)):
        raise ValidationError(f"{label} must be a list")
    accepted, rejected = [], []
    for raw in items:
        try:
            accepted.append(parser(raw, doors))
        except ValidationError as exc:
            rejected.append({"record": raw, "reason": str(exc)})
    accepted.sort()
    rejected.sort(key=lambda item: (item["reason"], repr(sorted(item["record"].items()))
                                    if isinstance(item["record"], dict) else repr(item["record"])))
    return accepted, rejected


def normalize_samples(items, doors):
    return _normalise(items, parse_sample, doors, "samples")


def normalize_events(items, doors):
    return _normalise(items, parse_event, doors, "events")


def normalize_reviews(items, doors):
    return _normalise(items, parse_review, doors, "reviews")


def parse_upload(payload, doors):
    """Validate a whole upload payload.

    ``payload`` is a mapping with optional ``samples``, ``events`` and
    ``reviews`` lists.  Returns ``(accepted, rejected)`` where *accepted* maps
    kind to canonical records.
    """
    if not isinstance(payload, dict):
        raise ValidationError("payload must be a JSON object")
    unknown = set(payload) - {"samples", "events", "reviews"}
    if unknown:
        raise ValidationError(f"unknown fields: {sorted(unknown)}")
    accepted, rejected = {}, []
    for key, normaliser in (
        ("samples", normalize_samples),
        ("events", normalize_events),
        ("reviews", normalize_reviews),
    ):
        items, bad = normaliser(payload.get(key), doors)
        accepted[key] = items
        rejected.extend(bad)
    rejected.sort(key=lambda item: (item["reason"], repr(item["record"])))
    return accepted, rejected
