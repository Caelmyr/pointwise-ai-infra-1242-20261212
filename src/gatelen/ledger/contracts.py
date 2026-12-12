"""Ledger contracts."""

from dataclasses import dataclass


@dataclass(frozen=True)
class LedgerState:
    """Canonical, order-independent view of every accepted record."""

    samples: tuple
    events: tuple
    reviews: tuple

    def samples_for(self, door):
        return [value for record_door, _ident, value in self.samples if record_door == door]

    def events_for(self, door):
        return [
            {"event_id": ident, "value": value}
            for record_door, ident, value in self.events
            if record_door == door
        ]

    def reviews_for(self, door):
        return [
            {"review_id": ident, "value": value}
            for record_door, ident, value in self.reviews
            if record_door == door
        ]

    def counts(self):
        return {
            "samples": len(self.samples),
            "events": len(self.events),
            "reviews": len(self.reviews),
        }

    def as_dict(self):
        return {
            "samples": [
                {"door": door, "sample_id": ident, "value": value}
                for door, ident, value in self.samples
            ],
            "events": [
                {"door": door, "event_id": ident, "value": value}
                for door, ident, value in self.events
            ],
            "reviews": [
                {"door": door, "review_id": ident, "value": value}
                for door, ident, value in self.reviews
            ],
        }
