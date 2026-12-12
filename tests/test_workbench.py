import unittest

from gatelen.baseline.service import resolve_baseline
from gatelen.evidence.service import assess_all
from gatelen.permits.contracts import CLOSED, HOLD, OPEN, PLATFORM_HOLD
from gatelen.permits.service import issue
from gatelen.workbench import Workbench
from tests.support import (
    DOORS,
    all_orders,
    decision,
    jitter_payload,
    payload,
    run,
    signature,
)


class TestWorkbench(unittest.TestCase):
    def test_full_cycle_documented_case(self):
        result = run(jitter_payload())
        self.assertEqual(result["doors"]["D1"]["action"], OPEN)
        self.assertEqual(result["doors"]["D2"]["action"], HOLD)
        self.assertEqual(result["release"]["actions"], {"D1": OPEN, "D2": HOLD})
        self.assertTrue(result["permit_valid"])

    def test_platform_hold_documented_case(self):
        result = run(jitter_payload(), PLATFORM_HOLD)
        self.assertEqual(result["doors"]["D1"]["action"], CLOSED)
        self.assertEqual(result["doors"]["D2"]["action"], CLOSED)
        self.assertEqual(result["release"]["actions"], {"D1": CLOSED, "D2": CLOSED})

    def test_decision_is_invariant_under_sample_order(self):
        expected = signature(run(jitter_payload()))
        for candidate in all_orders(jitter_payload()):
            self.assertEqual(signature(run(candidate)), expected)

    def test_outliers_do_not_change_decision(self):
        base = jitter_payload()
        contaminated = payload(
            samples=base["samples"] + [
                {"door": "D1", "value": 999, "sample_id": "wild-1"},
                {"door": "D2", "value": 1000, "sample_id": "wild-2"},
                {"door": "D1", "value": 0, "sample_id": "wild-3"},
            ],
            events=base["events"],
            reviews=base["reviews"],
        )
        # The raw ledger legitimately records the extra readings, so the state
        # digest may differ; the decision, evidence and door commands must not.
        self.assertEqual(decision(run(contaminated)), decision(run(base)))

    def test_duplicate_upload_is_idempotent(self):
        wb = Workbench()
        wb.ingest(jitter_payload())
        first = wb.execute({}, "door-permit")
        wb.ingest(jitter_payload())
        second = wb.execute({}, "door-permit")
        self.assertEqual(signature(first), signature(second))

    def test_rejected_records_surface(self):
        base = jitter_payload()
        base["samples"].append({"door": "DX", "value": 10})
        base["events"].append({"door": "D1", "value": -5, "event_id": "bad"})
        result = run(base)
        self.assertEqual(len(result["rejected"]), 2)
        self.assertEqual(result["doors"]["D1"]["action"], OPEN)

    def test_empty_input_closes_everything(self):
        result = run(payload())
        self.assertEqual(result["doors"]["D1"]["action"], HOLD)
        self.assertEqual(result["doors"]["D2"]["action"], HOLD)

    def test_restart_readback_preserves_decision(self):
        wb = Workbench()
        wb.ingest(jitter_payload())
        before = wb.execute({}, "door-permit")
        snapshot = wb.snapshot()

        rebuilt = Workbench.from_snapshot(snapshot, baseline={"D1": 40, "D2": 40})
        after = rebuilt.execute({}, "door-permit")

        self.assertEqual(before["state_digest"], after["state_digest"])
        self.assertEqual(before["permit"]["permit_id"], after["permit"]["permit_id"])
        self.assertEqual(before["release"]["release_id"], after["release"]["release_id"])
        self.assertEqual(signature(before), signature(after))

    def test_restart_readback_after_later_upload_is_stale(self):
        wb = Workbench()
        wb.ingest(jitter_payload())
        snapshot = wb.snapshot()
        wb.ingest(payload(samples=[{"door": "D2", "value": 41, "sample_id": "late"}]))

        rebuilt = Workbench.from_snapshot(snapshot, baseline={"D1": 40, "D2": 40})
        self.assertNotEqual(rebuilt.snapshot()["digest"], wb.snapshot()["digest"])

    def test_permit_binds_to_door_range(self):
        result = run(jitter_payload())
        permit_data = result["permit"]
        self.assertEqual(tuple(permit_data["scope"]), DOORS)
        self.assertEqual(permit_data["actions"],
                         [{"door": "D1", "action": OPEN}, {"door": "D2", "action": HOLD}])

    def test_three_door_scope(self):
        doors = ("D1", "D2", "D3")
        upload = payload(
            samples=[
                {"door": "D1", "value": 40, "sample_id": "a"},
                {"door": "D2", "value": 40, "sample_id": "b"},
                {"door": "D3", "value": 40, "sample_id": "c"},
            ],
            events=[{"door": door, "value": 120, "event_id": f"{door}-e"} for door in doors],
            reviews=[{"door": "D1", "value": 40, "review_id": "r1"}],
        )
        result = run(upload, doors=doors, baseline=40)
        self.assertEqual(tuple(result["permit"]["scope"]), doors)
        self.assertEqual(result["doors"]["D1"]["action"], OPEN)
        self.assertEqual(result["doors"]["D2"]["action"], HOLD)
        self.assertEqual(result["doors"]["D3"]["action"], HOLD)

    def test_permit_rejects_other_door_set(self):
        wb = Workbench()
        wb.ingest(jitter_payload())
        permit, reports = wb.permit("door-permit")
        state = wb.state()
        from gatelen.permits.service import verify
        ok, _reason = verify(permit, state, reports, ("D2", "D1"))
        self.assertFalse(ok)

    def test_state_digest_stable_across_instances(self):
        one = run(jitter_payload())
        two = run(jitter_payload())
        self.assertEqual(one["state_digest"], two["state_digest"])


if __name__ == "__main__":
    unittest.main()
