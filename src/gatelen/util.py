"""Shared validation, canonicalisation and digest helpers.

Everything GateLen persists is canonicalised with :func:`canonical_json` so
that state digests, permit identifiers and replayed decisions do not depend on
dictionary insertion order, upload order or process restart.
"""

import hashlib
import json

MAX_COUNT = 1_000_000
MAX_ID_LEN = 128
MAX_NAME_LEN = 64


class ValidationError(ValueError):
    """Raised when an incoming sample/event/review is malformed."""


def canonical_json(value):
    """Return a stable JSON encoding (sorted keys, no whitespace)."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def digest(value):
    """Return the hex SHA-256 of the canonical JSON encoding of *value*."""
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def is_int(value):
    """True for integers, excluding booleans (bool is an int subclass)."""
    return isinstance(value, int) and not isinstance(value, bool)


def validate_count(value, field="value"):
    """Validate a passenger count: a non-negative, bounded integer."""
    if not is_int(value):
        raise ValidationError(f"{field} must be an integer")
    if value < 0 or value > MAX_COUNT:
        raise ValidationError(f"{field} out of range 0..{MAX_COUNT}")
    return value


def validate_name(value, field="door"):
    """Validate a short identifier such as a door name."""
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a string")
    name = value.strip()
    if not name or len(name) > MAX_NAME_LEN:
        raise ValidationError(f"{field} must be 1..{MAX_NAME_LEN} characters")
    return name


def validate_id(value, field="sample_id"):
    """Validate an optional opaque identifier; ``None`` becomes ``''``."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a string")
    ident = value.strip()
    if len(ident) > MAX_ID_LEN:
        raise ValidationError(f"{field} must be at most {MAX_ID_LEN} characters")
    return ident


def validate_door(door, doors):
    """Validate *door* against the configured door set."""
    name = validate_name(door)
    if name not in doors:
        raise ValidationError(f"unknown door {name!r}; expected one of {list(doors)}")
    return name
