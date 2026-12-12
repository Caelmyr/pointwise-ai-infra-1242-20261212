"""Permit contracts.

A permit is scoped to a set of doors and binds its authorisation to the exact
ledger + evidence + request content it was issued against.  Handing the permit
to a different door, or presenting it after the state changed, fails closed.
"""

from dataclasses import dataclass

OPEN = "open"
HOLD = "hold"
CLOSED = "closed"

ACTIONS = (OPEN, HOLD, CLOSED)

PLATFORM_HOLD = "platform-hold"
DOOR_PERMIT = "door-permit"
DECISIONS = (PLATFORM_HOLD, DOOR_PERMIT)


@dataclass(frozen=True)
class DoorAction:
    door: str
    action: str

    def as_dict(self):
        return {"door": self.door, "action": self.action}


@dataclass(frozen=True)
class Permit:
    permit_id: str
    decision: str
    scope: tuple
    actions: tuple
    evidence_status: dict
    state_digest: str
    reviewed: tuple

    def as_dict(self):
        return {
            "permit_id": self.permit_id,
            "decision": self.decision,
            "scope": list(self.scope),
            "actions": [action.as_dict() for action in self.actions],
            "evidence_status": dict(self.evidence_status),
            "state_digest": self.state_digest,
            "reviewed": list(self.reviewed),
        }

    def action_for(self, door):
        for action in self.actions:
            if action.door == door:
                return action.action
        return None
