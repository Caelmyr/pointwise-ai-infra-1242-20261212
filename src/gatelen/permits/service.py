"""Door permission policy.

Two decisions are offered:

``platform-hold``
    Both doors close.  This is the safe default and the only decision that is
    always permitted; it never depends on adjudication.

``door-permit``
    Per-door opening.  A door is granted ``open`` only when its *own* evidence
    is ``falsified`` — that is, positive evidence that the reported spike is a
    counter artefact.  A door whose evidence is ``unresolved`` (for example a
    spike no recount covers) stays closed, even inside an otherwise permissive
    decision.  ``hold`` is the closed state for a door that is not opened.

Permits bind to the door scope, each door's evidence status and a digest of the
ledger state, so a permit cannot be reused for another door or after new
samples arrive.
"""

from gatelen.evidence.contracts import FALSIFIED
from gatelen.permits.contracts import (
    CLOSED,
    DECISIONS,
    DOOR_PERMIT,
    HOLD,
    OPEN,
    PLATFORM_HOLD,
    DoorAction,
    Permit,
)
from gatelen.util import ValidationError, digest, validate_door, validate_name

DECISION_PURPOSE = {
    PLATFORM_HOLD: "close every door while counts are untrusted",
    DOOR_PERMIT: "admit only doors whose evidence proves the spike is jitter",
}


def state_digest(state):
    return digest(state.as_dict())


def decide(state, reports, doors, decision=DOOR_PERMIT):
    """Evaluate a decision and return the ordered per-door actions."""
    if decision not in DECISIONS:
        raise ValidationError(f"unknown decision {decision!r}; expected {list(DECISIONS)}")
    doors = tuple(doors)
    actions = []
    for door in doors:
        if decision == PLATFORM_HOLD:
            actions.append(DoorAction(door=door, action=CLOSED))
        elif reports[door].status == FALSIFIED:
            actions.append(DoorAction(door=door, action=OPEN))
        else:
            actions.append(DoorAction(door=door, action=HOLD))
    return tuple(actions)


def _content(decision, scope, actions, reports, state_digest_value, reviewed):
    return {
        "decision": decision,
        "scope": list(scope),
        "actions": [action.as_dict() for action in actions],
        "evidence_status": {door: reports[door].status for door in scope},
        "state_digest": state_digest_value,
        "reviewed": list(reviewed),
    }


def reviewed_doors(state):
    """Doors that carry at least one manual recount, sorted for determinism."""
    seen = {door for door, _ident, _value in state.reviews}
    return tuple(sorted(seen))


def issue(state, reports, doors, decision=DOOR_PERMIT):
    """Issue a permit bound to the current ledger state and evidence."""
    doors = tuple(doors)
    actions = decide(state, reports, doors, decision)
    reviewed = reviewed_doors(state)
    current = state_digest(state)
    content = _content(decision, doors, actions, reports, current, reviewed)
    return Permit(
        permit_id=digest(content),
        decision=decision,
        scope=doors,
        actions=actions,
        evidence_status=content["evidence_status"],
        state_digest=current,
        reviewed=reviewed,
    )


def verify(permit, state, reports, doors):
    """Re-check a permit against the current state; returns ``(ok, reason)``."""
    doors = tuple(doors)
    if tuple(permit.scope) != doors:
        return False, "permit scope does not match the door set"
    if permit.decision not in DECISIONS:
        return False, "permit decision is unknown"
    if permit.state_digest != state_digest(state):
        return False, "permit was issued against a different ledger state"
    current = {door: reports[door].status for door in doors}
    if dict(permit.evidence_status) != current:
        return False, "permit evidence status is stale"
    expected = decide(state, reports, doors, permit.decision)
    if tuple(permit.actions) != expected:
        return False, "permit actions do not follow from current evidence"
    if tuple(permit.reviewed) != reviewed_doors(state):
        return False, "permit review set is stale"
    if permit.decision == PLATFORM_HOLD:
        if any(action.action != CLOSED for action in permit.actions):
            return False, "platform-hold permit must close every door"
    return True, "ok"


def for_door(permit, door, doors):
    """Return the permit's action for *door*, failing closed if out of scope."""
    door = validate_door(door, tuple(doors))
    if door not in tuple(permit.scope):
        return CLOSED, f"door {door} outside permit scope"
    action = permit.action_for(door)
    if action is None:
        return CLOSED, f"door {door} has no action in permit"
    return action, "ok"


def authorize(permit, state, reports, door, doors):
    """Authorise a single door against *permit*; fails closed.

    Returns ``(ok, result)`` where *result* is the door's action when ``ok`` is
    true and the rejection reason when it is false.
    """
    door = validate_name(door)
    ok, reason = verify(permit, state, reports, doors)
    if not ok:
        return False, reason
    action, scope_reason = for_door(permit, door, doors)
    if action == CLOSED and scope_reason != "ok":
        return False, scope_reason
    return True, action
