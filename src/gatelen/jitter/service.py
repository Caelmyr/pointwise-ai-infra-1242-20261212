"""Robust statistics for noisy passenger counts.

Counter jitter is treated conservatively: the estimator is an *upper* median
so a burst of inflated readings is never smoothed away, while a median absolute
deviation filter removes wild readings once there are enough observations to
tell them apart.  Every function is a pure function of the multiset of values,
so results are invariant under the order in which samples arrived.
"""

OUTLIER_FACTOR = 3.0


def median(values):
    """Upper median of *values*; keeps counts integral and errs high."""
    ordered = sorted(values)
    if not ordered:
        return None
    return ordered[len(ordered) // 2]


def mad(values, center=None):
    """Median absolute deviation around *center* (upper-median based)."""
    if not values:
        return None
    if center is None:
        center = median(values)
    return median([abs(value - center) for value in values])


def outliers(values, factor=OUTLIER_FACTOR):
    """Return the values farther than ``factor * MAD`` from the centre.

    With fewer than three observations, or when the MAD is zero, no value can
    be distinguished statistically and the result is empty.
    """
    if len(values) < 3:
        return []
    center = median(values)
    spread = mad(values, center)
    if not spread:
        return []
    limit = factor * spread
    return [value for value in values if abs(value - center) > limit]


def robust_center(values, factor=OUTLIER_FACTOR):
    """Order-invariant robust centre of *values*.

    The centre is the upper median of the values left after iteratively
    discarding readings that sit more than ``factor`` MADs away.  The upper
    median deliberately keeps an unresolved upward anomaly visible instead of
    averaging it into the baseline.
    """
    kept = sorted(values)
    if not kept:
        return None
    center = median(kept)
    for _ in range(8):
        if len(kept) < 3:
            break
        spread = mad(kept, center)
        if not spread:
            break
        limit = factor * spread
        trimmed = [value for value in kept if abs(value - center) <= limit]
        if not trimmed or len(trimmed) == len(kept):
            break
        new_center = median(trimmed)
        kept = trimmed
        if new_center == center:
            break
        center = new_center
    return center


def summarize(values, reference=None):
    """Diagnostic summary of a multiset of readings."""
    ordered = sorted(values)
    info = {
        "n": len(ordered),
        "center": robust_center(ordered),
        "median": median(ordered),
        "mad": mad(ordered) if ordered else None,
        "outliers": outliers(ordered),
        "min": ordered[0] if ordered else None,
        "max": ordered[-1] if ordered else None,
    }
    if reference is not None:
        info["reference"] = reference
    return info
