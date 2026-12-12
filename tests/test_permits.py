import unittest

from gatelen.baseline.service import resolve_baseline
from gatelen.evidence.service import assess_all
from gatelen.intake.service import parse_upload
from gatelen.ledger.service import Ledger
from gatelen.permits.contracts import CLOSED, HOLD, OPEN, PLATFORM_HOLD
from gatelen.permits.service import authorize, decide, for_door, issue, verify
from gatelen.util import ValidationError
from tests.support import DOORS, jitter_payload, payload


def build(upload, decision="door-permit", doors=DOORS, baseline=40):
    ledger = Ledger(doors)
    accepted, _ = parse_upload(upload, doors)
    ledger.apply(accepted)
    state = ledger.state()
    baseline_obj = resolve_baseline(baseline, doors)
    reports = assess_all(state, baseline_obj, doors)
    return state, reports, issue(state, reports, doors, decision)


class TestPermits(unittest.TestCase):
    def test_documented_decision_opens_d1_holds_d2(self):
        _state, _reports, permit = build(jitter_payload())
        self.assertEqual(permit.action_for("D1"), OPEN)
        self.assertEqual(permit.action_for("D2"), HOLD)

    def test_platform_hold_closes_every_door(self):
        _state, _reports, permit = build(jitter_payload(), PLATFORM_HOLD)
        for door in DOORS:
            self.assertEqual(permit.action_for(door), CLOSED)

    def test_no_recount_means_nothing_opens(self):
        upload = jitter_payload()
        upload["reviews"] = []
        _state, _reports, permit = build(upload)
        for door in DOORS:
            self.assertEqual(permit.action_for(door), HOLD)

    def test_d2_recount_of_baseline_opens_d2_only(self):
        upload = jitter_payload()
        upload["reviews"].append({"door": "D2", "value": 40, "review_id": "D2-r1"})
        _state, _reports, permit = build(upload)
        self.assertEqual(permit.action_for("D1"), OPEN)
        self.assertEqual(permit.action_for("D2"), OPEN)

    def test_sustained_evidence_does_not_open(self):
        # D1 noise is genuinely elevated: sustained, so it must stay closed.
        upload = payload(
            samples=[{"door": "D1", "value": 120, "sample_id": f"s{i}"} for i in range(5)],
            events=[{"door": "D1", "value": 121, "event_id": "e"}],
            reviews=[{"door": "D1", "value": 121, "review_id": "r"}],
        )
        _state, _reports, permit = build(upload)
        self.assertEqual(permit.action_for("D1"), HOLD)

    def test_permit_id_is_stable_for_same_state(self):
        _, _, one = build(jitter_payload())
        _, _, two = build(jitter_payload())
        self.assertEqual(one.permit_id, two.permit_id)

    def test_permit_id_changes_with_state(self):
        upload = jitter_payload()
        upload["samples"].append({"door": "D2", "value": 41, "sample_id": "extra"})
        _, _, one = build(jitter_payload())
        _, _, two = build(upload)
        self.assertNotEqual(one.permit_id, two.permit_id)

    def test_decisions_differ(self):
        _, _, permit = build(jitter_payload())
        _, _, hold = build(jitter_payload(), PLATFORM_HOLD)
        self.assertNotEqual(permit.permit_id, hold.permit_id)

    def test_unknown_decision_rejected(self):
        state, reports, _permit = build(jitter_payload())
        with self.assertRaises(ValidationError):
            decide(state, reports, DOORS, "open-everything")
        with self.assertRaises(ValidationError):
            issue(state, reports, DOORS, "open-everything")

    def test_verify_accepts_fresh_permit(self):
        state, reports, permit = build(jitter_payload())
        ok, reason = verify(permit, state, reports, DOORS)
        self.assertTrue(ok, reason)

    def test_verify_rejects_stale_permit(self):
        state, reports, permit = build(jitter_payload())
        ledger = Ledger(DOORS)
        accepted, _ = parse_upload(
            payload(samples=[{"door": "D2", "value": 42, "sample_id": "late"}]), DOORS)
        ledger.apply(accepted)
        new_state = ledger.state()
        new_reports = assess_all(new_state, resolve_baseline(40, DOORS), DOORS)
        ok, reason = verify(permit, new_state, new_reports, DOORS)
        self.assertFalse(ok)
        self.assertIn("different ledger state", reason)

    def test_authorize_d1_open(self):
        state, reports, permit = build(jitter_payload())
        ok, action = authorize(permit, state, reports, "D1", DOORS)
        self.assertTrue(ok)
        self.assertEqual(action, OPEN)

    def test_authorize_d2_hold(self):
        state, reports, permit = build(jitter_payload())
        ok, action = authorize(permit, state, reports, "D2", DOORS)
        self.assertTrue(ok)
        self.assertEqual(action, HOLD)

    def test_authorize_rejects_mismatched_door_set(self):
        state, reports, permit = build(jitter_payload())
        ok, result = authorize(permit, state, reports, "D2", ("D2", "D1"))
        self.assertFalse(ok)
        self.assertIn("door set", result)

    def test_for_door_rejects_door_outside_permit_scope(self):
        _state, _reports, permit = build(jitter_payload())
        self.assertEqual(for_door(permit, "D3", ("D1", "D2", "D3"))[0], CLOSED)
        self.assertIn("scope", for_door(permit, "D3", ("D1", "D2", "D3"))[1])

    def test_authorize_rejects_unknown_door(self):
        state, reports, permit = build(jitter_payload())
        with self.assertRaises(ValidationError):
            authorize(permit, state, reports, "D9", DOORS)

    def test_authorize_fails_closed_for_stale_permit(self):
        state, reports, permit = build(jitter_payload())
        report_mutation = dict(reports)
        report_mutation["D1"] = reports["D2"]  # deliberately inconsistent
        ok, _reason = authorize(permit, state, report_mutation, "D1", DOORS)
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
