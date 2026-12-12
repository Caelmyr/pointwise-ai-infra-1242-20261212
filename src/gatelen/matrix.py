"""Scenario matrix.

A deterministic catalogue of ``(seed, reported, baseline-shift)`` triples used by
the demo, the benchmark and the fuzz harness.  It is generated from the same
closed form as the original 1200-row table, so it stays compact in source while
covering the full grid of blocks and offsets.
"""

BLOCKS = 40
OFFSETS = 30
BASE_REPORTED = 20
BASE_SHIFT = 90
SHIFT_RANGE = 40

CASES = tuple(
    (block * OFFSETS + offset,
     BASE_REPORTED + offset,
     BASE_SHIFT + (7 * offset + 10 * block) % SHIFT_RANGE)
    for block in range(BLOCKS)
    for offset in range(OFFSETS)
)


def cases():
    """Return the immutable scenario catalogue."""
    return CASES
