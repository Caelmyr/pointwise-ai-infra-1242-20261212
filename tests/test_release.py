import unittest

from gatelen.baseline.service import resolve_baseline
from gatelen.evidence.service import assess_all
from gatelen.intake.service import parse_upload
from gatelen.ledger.service import Ledger
from gatelen.permits.contracts import CLOSED, HOLD, OPEN, PLATFORM_HOLD
from gatelen.permits.service import issue
from gatelen.release.contracts import VALID_ACTIONS
from gatelen.release.service import ReleaseError, release, release_snapshot
from tests.support import DOORS, jitter_payload


def build(upload=None, decision="door-permit"):
    ledger = Ledger(DOORS)
    accepted, _ = parse_upload(upload if upload is not None else jitter_payload(), DOORS)
    ledger.apply(accepted)
    state = ledger.state()
    reports = assess_all(state, resolve_baseline(40, DOORS), DOORS)
    return state, reports, issue(state, reports, DOORS, decision)


class TestRelease(unittest.TestCase):
    def test_release_mirrors_permit_actions(self):
        state, reports, permit = build()
        released = release(permit, state, reports, DOORS)
        self.assertEqual(released.actions, {"D1": OPEN, "D2": HOLD})
        self.assertEqual(released.decision, "door-permit")

    def test_platform_hold_release_closes_all(self):
        state, reports, permit = build(decision=PLATFORM_HOLD)
        released = release(permit, state, reports, DOORS)
        self.assertEqual(released.actions, {"D1": CLOSED, "D2": CLOSED})

    def test_release_only_emits_valid_actions(self):
        state, reports, permit = build()
        released = release(permit, state, reports, DOORS)
        for action in released.actions.values():
            self.assertIn(action, VALID_ACTIONS)

    def test_release_id_is_stable(self):
        state, reports, permit = build()
        self.assertEqual(release(permit, state, reports, DOORS).release_id,
                         release(permit, state, reports, DOORS).release_id)

    def test_release_rejects_stale_permit(self):
        state, reports, permit = build()
        other_state, other_reports, _ = build(
            {"samples": [{"door": "D2", "value": 77, "sample_id": "late"}],
             "events": [], "reviews": []})
        with self.assertRaises(ReleaseError):
            release(permit, other_state, other_reports, DOORS)

    def test_release_round_trip(self):
        state, reports, permit = build()
        released = release(permit, state, reports, DOORS)
        restored = release_snapshot(released.as_dict())
        self.assertEqual(restored, released)

    def test_release_snapshot_rejects_tampering(self):
        state, reports, permit = build()
        data = release(permit, state, reports, DOORS).as_dict()
        data["actions"]["D2"] = OPEN
        with self.assertRaises(ReleaseError):
            release_snapshot(data)

    def test_release_snapshot_rejects_missing_fields(self):
        with self.assertRaises(ReleaseError):
            release_snapshot({"permit_id": "x"})

    def test_release_snapshot_rejects_bad_action(self):
        state, reports, permit = build()
        data = release(permit, state, reports, DOORS).as_dict()
        data["actions"]["D1"] = "ajar"
        data.pop("release_id")
        with self.assertRaises(ReleaseError):
            release_snapshot(data)


if __name__ == "__main__":
    unittest.main()
