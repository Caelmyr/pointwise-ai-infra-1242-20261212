"""Baseline resolution and estimation."""

from gatelen.baseline.contracts import DEFAULT_BASELINE, Baseline
from gatelen.jitter.service import robust_center
from gatelen.util import ValidationError, is_int, validate_count


def resolve_baseline(spec, doors):
    """Resolve a baseline specification to a :class:`Baseline`.

    *spec* may be ``None`` (use the documented default), an integer applied to
    every door, or a mapping covering every configured door.
    """
    doors = tuple(doors)
    if spec is None:
        spec = DEFAULT_BASELINE
    if is_int(spec):
        value = validate_count(spec, "baseline")
        return Baseline(tuple((door, value) for door in doors))
    if isinstance(spec, dict):
        unknown = set(spec) - set(doors)
        if unknown:
            raise ValidationError(f"baseline for unknown doors: {sorted(unknown)}")
        missing = [door for door in doors if door not in spec]
        if missing:
            raise ValidationError(f"baseline missing doors: {missing}")
        return Baseline(tuple((door, validate_count(spec[door], f"baseline[{door}]"))
                              for door in doors))
    raise ValidationError("baseline must be an integer or a door mapping")


def tolerance_for(baseline):
    """Distance within which a count is considered equal to the baseline."""
    return max(1, min(10, baseline // 10))


def estimate(values):
    """Estimate a baseline from quiet background samples."""
    return robust_center(values)
