"""Immutable intake records.

A *sample* is one raw passenger-counter reading, an *event* is a reported
count that must be adjudicated, and a *review* is a manual recount.  Records
carry an optional identifier so that retries can be de-duplicated.
"""

from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class Sample:
    door: str
    sample_id: str
    value: int

    kind = "sample"

    def as_record(self):
        return {"door": self.door, "sample_id": self.sample_id, "value": self.value}


@dataclass(frozen=True, order=True)
class Event:
    door: str
    event_id: str
    value: int

    kind = "event"

    def as_record(self):
        return {"door": self.door, "event_id": self.event_id, "value": self.value}


@dataclass(frozen=True, order=True)
class Review:
    door: str
    review_id: str
    value: int

    kind = "review"

    def as_record(self):
        return {"door": self.door, "review_id": self.review_id, "value": self.value}
