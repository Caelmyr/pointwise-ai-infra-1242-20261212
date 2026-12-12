"""The GateLen workbench: intake -> ledger -> evidence -> permit -> release.

The workbench is intentionally a thin orchestration layer.  Each stage is a
pure function of the previous stage's output, and the ledger can be snapshotted
and rebuilt, so a decision can be reproduced exactly after a restart.
"""

from gatelen.baseline.service import resolve_baseline
from gatelen.evidence.service import assess_all
from gatelen.intake.service import parse_upload
from gatelen.ledger.service import Ledger
from gatelen.permits.contracts import DECISIONS, DOOR_PERMIT
from gatelen.permits.service import for_door, issue, verify
from gatelen.release.service import ReleaseError, release
from gatelen.util import digest

DEFAULT_DOORS = ("D1", "D2")


def state_digest_of(state):
    return digest(state.as_dict())


class Workbench:
    """Stateful pipeline over a fixed set of doors."""

    def __init__(self, doors=DEFAULT_DOORS, baseline=None):
        self.doors = tuple(doors)
        if not self.doors:
            raise ValueError("at least one door is required")
        self.baseline = resolve_baseline(baseline, self.doors)
        self.ledger = Ledger(self.doors)

    # -- stages ---------------------------------------------------------
    def ingest(self, payload):
        """Validate and apply an upload payload; returns ``(accepted, rejected)``."""
        accepted, rejected = parse_upload(payload, self.doors)
        self.ledger.apply(accepted)
        return accepted, rejected

    def state(self):
        return self.ledger.state()

    def assess(self):
        return assess_all(self.state(), self.baseline, self.doors)

    def permit(self, decision=DOOR_PERMIT):
        reports = self.assess()
        return issue(self.state(), reports, self.doors, decision), reports

    def release(self, permit):
        reports = self.assess()
        return release(permit, self.state(), reports, self.doors)

    def execute(self, payload, decision=DOOR_PERMIT):
        """Run a full decision cycle over *payload*."""
        if decision not in DECISIONS:
            raise ValueError(f"invalid decision {decision!r}")
        _accepted, rejected = self.ingest(payload)
        state = self.state()
        reports = self.assess()
        permit = issue(state, reports, self.doors, decision)
        try:
            released = release(permit, state, reports, self.doors)
            release_error = None
            release_record = released.as_dict()
        except ReleaseError as exc:  # pragma: no cover - defensive
            release_error = str(exc)
            release_record = None
        ok, reason = verify(permit, state, reports, self.doors)
        doors = {}
        for door in self.doors:
            doors[door] = {
                "evidence": reports[door].status,
                "action": for_door(permit, door, self.doors)[0],
            }
        return {
            "baseline": self.baseline.as_dict(),
            "decision": decision,
            "doors": doors,
            "evidence": {door: reports[door].as_dict() for door in self.doors},
            "permit": permit.as_dict(),
            "permit_valid": ok,
            "permit_reason": reason,
            "release": release_record,
            "release_error": release_error,
            "rejected": rejected,
            "state_digest": state_digest_of(state),
        }

    # -- persistence ----------------------------------------------------
    state_digest = staticmethod(state_digest_of)

    def snapshot(self):
        return self.ledger.snapshot()

    @classmethod
    def from_snapshot(cls, snapshot, doors=DEFAULT_DOORS, baseline=None):
        wb = cls(doors=doors, baseline=baseline)
        wb.ledger = Ledger.from_snapshot(snapshot, wb.doors)
        return wb
