"""Evidence contracts.

Each report is bound to exactly one door.  Reports never embed another door's
readings, so evidence for D1 and D2 cannot be confused by construction.
"""

from dataclasses import dataclass, field

FALSIFIED = "falsified"
UNRESOLVED = "unresolved"
SUSTAINED = "sustained"

STATUSES = (FALSIFIED, UNRESOLVED, SUSTAINED)


@dataclass(frozen=True)
class EventAssessment:
    event_id: str
    value: int
    delta_baseline: int
    delta_noise: int
    explained_by_noise: bool
    abnormal: bool
    corroborated_by_recount: bool

    def as_dict(self):
        return {
            "event_id": self.event_id,
            "value": self.value,
            "delta_baseline": self.delta_baseline,
            "delta_noise": self.delta_noise,
            "explained_by_noise": self.explained_by_noise,
            "abnormal": self.abnormal,
            "corroborated_by_recount": self.corroborated_by_recount,
        }


@dataclass(frozen=True)
class EvidenceReport:
    """Adjudication of one door's events against that door's own noise."""

    door: str
    status: str
    baseline: int
    noise_center: int
    tolerance: int
    sample_count: int
    events: tuple = ()
    noise: dict = field(default_factory=dict)
    recount: object = None
    recount_confirms_baseline: bool = False

    def as_dict(self):
        return {
            "door": self.door,
            "status": self.status,
            "baseline": self.baseline,
            "noise_center": self.noise_center,
            "tolerance": self.tolerance,
            "sample_count": self.sample_count,
            "events": [event.as_dict() for event in self.events],
            "noise": dict(self.noise),
            "recount": self.recount,
            "recount_confirms_baseline": self.recount_confirms_baseline,
        }
