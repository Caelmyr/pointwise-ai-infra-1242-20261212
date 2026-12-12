"""Baseline configuration contract."""

from dataclasses import dataclass

DEFAULT_BASELINE = 40


@dataclass(frozen=True)
class Baseline:
    """Per-door expected passenger count before any event."""

    values: tuple

    def for_door(self, door):
        return dict(self.values).get(door)

    def as_dict(self):
        return dict(self.values)
