"""Release of door commands from a verified permit.

Release is the only place that emits an ``open`` command, and it only does so
for a permit that still verifies against the current ledger state.  The release
record is plain data with a digest, so it can be persisted, read back after a
restart and compared field by field.
"""

from gatelen.permits.contracts import CLOSED, HOLD, OPEN
from gatelen.permits.service import verify
from gatelen.release.contracts import Release
from gatelen.util import digest


class ReleaseError(RuntimeError):
    """Raised when a permit cannot be released."""


def release(permit, state, reports, doors):
    """Produce a :class:`Release` for a valid permit, or raise."""
    doors = tuple(doors)
    ok, reason = verify(permit, state, reports, doors)
    if not ok:
        raise ReleaseError(reason)
    actions = {door: CLOSED for door in doors}
    for action in permit.actions:
        if action.door not in actions:
            raise ReleaseError(f"permit names out-of-scope door {action.door}")
        if action.action not in (OPEN, HOLD, CLOSED):
            raise ReleaseError(f"invalid action {action.action!r}")
        actions[action.door] = action.action
    content = {
        "permit_id": permit.permit_id,
        "decision": permit.decision,
        "doors": list(doors),
        "actions": actions,
        "state_digest": permit.state_digest,
    }
    return Release(
        release_id=digest(content),
        permit_id=permit.permit_id,
        decision=permit.decision,
        doors=doors,
        actions=actions,
        state_digest=permit.state_digest,
    )


def release_snapshot(value):
    """Read back a release from persisted plain data."""
    if not isinstance(value, dict):
        raise ReleaseError("release snapshot must be an object")
    missing = [field for field in ("permit_id", "decision", "doors", "actions", "state_digest")
               if field not in value]
    if missing:
        raise ReleaseError(f"release snapshot missing fields: {missing}")
    if set(value["actions"]) != set(value["doors"]):
        raise ReleaseError("release actions do not cover the declared doors")
    for door, action in value["actions"].items():
        if action not in (OPEN, HOLD, CLOSED):
            raise ReleaseError(f"invalid action {action!r} for door {door}")
    content = {field: value[field] for field in
               ("permit_id", "decision", "doors", "actions", "state_digest")}
    expected = digest(content)
    if value.get("release_id") not in (None, expected):
        raise ReleaseError("release digest mismatch")
    return Release(
        release_id=expected,
        permit_id=value["permit_id"],
        decision=value["decision"],
        doors=tuple(value["doors"]),
        actions=dict(value["actions"]),
        state_digest=value["state_digest"],
    )
