"""Release contracts.

The release layer turns a verified permit into the physical door commands and
records the decision in an audit trail.  A release is only produced when the
permit verifies against the current state.
"""

from dataclasses import dataclass

from gatelen.permits.contracts import CLOSED, HOLD, OPEN

VALID_ACTIONS = (OPEN, HOLD, CLOSED)

RESTART_SAFE_FIELDS = ("permit_id", "decision", "doors", "actions", "state_digest")


@dataclass(frozen=True)
class Release:
    release_id: str
    permit_id: str
    decision: str
    doors: tuple
    actions: dict
    state_digest: str

    def as_dict(self):
        return {
            "release_id": self.release_id,
            "permit_id": self.permit_id,
            "decision": self.decision,
            "doors": list(self.doors),
            "actions": dict(self.actions),
            "state_digest": self.state_digest,
        }
