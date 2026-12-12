import unittest

from gatelen.baseline.service import resolve_baseline
from gatelen.evidence.service import assess_all, assess_door
from gatelen.intake.service import parse_upload
from gatelen.ledger.service import Ledger
from tests.support import DOORS, jitter_payload, payload


def state_for(upload):
    ledger = Ledger(DOORS)
    accepted, _ = parse_upload(upload, DOORS)
    ledger.apply(accepted)
    return ledger.state()


def reports_for(upload, baseline=40):
    ledger = Ledger(DOORS)
    accepted, _ = parse_upload(upload, DOORS)
    ledger.apply(accepted)
    return assess_all(ledger.state(), resolve_baseline(baseline, DOORS), DOORS)


class TestEvidence(unittest.TestCase):
    def test_documented_scenario_statuses(self):
        reports = reports_for(jitter_payload())
        self.assertEqual(reports["D1"].status, "falsified")
        self.assertEqual(reports["D2"].status, "unresolved")

    def test_d2_recount_is_its_own_evidence(self):
        base = jitter_payload()
        # A D2 recount of 40 falsifies D2 on its own merits.
        falsified = reports_for(payload(samples=base["samples"], events=base["events"],
                                        reviews=base["reviews"] + [
                                            {"door": "D2", "value": 40, "review_id": "D2-r1"}]))
        self.assertEqual(falsified["D2"].status, "falsified")
        # A D2 recount of the abnormal 120 sustains D2, and D1 is unaffected.
        sustained = reports_for(payload(samples=base["samples"], events=base["events"],
                                        reviews=base["reviews"] + [
                                            {"door": "D2", "value": 120, "review_id": "D2-r1"}]))
        self.assertEqual(sustained["D2"].status, "sustained")
        self.assertEqual(sustained["D1"].status, "falsified")

    def test_d1_evidence_not_applied_to_d2(self):
        reports = reports_for(jitter_payload())
        self.assertEqual(reports["D1"].recount, 40)
        self.assertIsNone(reports["D2"].recount)
        self.assertEqual(len(reports["D2"].events), 1)
        self.assertEqual(reports["D2"].events[0].value, 120)

    def test_unknown_door_is_unresolved(self):
        reports = reports_for(payload())
        self.assertEqual(reports["D1"].status, "unresolved")
        self.assertEqual(reports["D2"].status, "unresolved")

    def test_event_without_samples_is_unresolved(self):
        reports = reports_for(payload(events=[{"door": "D1", "value": 120, "event_id": "e"}]))
        self.assertEqual(reports["D1"].status, "unresolved")

    def test_elevated_noise_sustains(self):
        samples = [{"door": "D1", "value": 120, "sample_id": f"s{i}"} for i in range(5)]
        reports = reports_for(payload(samples=samples,
                                      events=[{"door": "D1", "value": 121, "event_id": "e"}]))
        self.assertEqual(reports["D1"].status, "sustained")

    def test_event_unexplained_by_stable_noise_stays_unresolved(self):
        # Baseline 200, stable noise at 200, reported event 120: no recount and
        # the noise does not explain it, so the door is unresolved (closed).
        samples = [{"door": "D1", "value": 200, "sample_id": f"s{i}"} for i in range(5)]
        reports = reports_for(payload(samples=samples,
                                      events=[{"door": "D1", "value": 120, "event_id": "e"}]),
                              baseline=200)
        self.assertEqual(reports["D1"].status, "unresolved")
        self.assertTrue(reports["D1"].events[0].abnormal)

    def test_noise_slightly_above_baseline_can_falsify(self):
        # Baseline 40, tolerance 4, stable noise at 43, event 46: the door's own
        # centre explains the reading even though it is >tolerance from baseline.
        samples = [{"door": "D1", "value": 43, "sample_id": f"s{i}"} for i in range(5)]
        reports = reports_for(payload(samples=samples,
                                      events=[{"door": "D1", "value": 46, "event_id": "e"}]))
        self.assertEqual(reports["D1"].status, "falsified")

    def test_elevated_noise_sustains(self):
        samples = [{"door": "D1", "value": 120, "sample_id": f"s{i}"} for i in range(5)]
        reports = reports_for(payload(samples=samples,
                                      events=[{"door": "D1", "value": 121, "event_id": "e"}]))
        self.assertEqual(reports["D1"].status, "sustained")

    def test_recount_of_abnormal_value_sustains(self):
        samples = [{"door": "D1", "value": 40, "sample_id": f"s{i}"} for i in range(5)]
        reports = reports_for(
            payload(samples=samples,
                    events=[{"door": "D1", "value": 120, "event_id": "e"}],
                    reviews=[{"door": "D1", "value": 120, "review_id": "r"}]))
        self.assertEqual(reports["D1"].status, "sustained")

    def test_report_is_json_safe(self):
        import json
        reports = reports_for(jitter_payload())
        json.dumps({door: report.as_dict() for door, report in reports.items()})

    def test_assessment_is_order_invariant(self):
        forward = reports_for(jitter_payload())
        reversed_upload = {key: list(reversed(value))
                           for key, value in jitter_payload().items()}
        backward = reports_for(reversed_upload)
        for door in DOORS:
            self.assertEqual(forward[door].as_dict(), backward[door].as_dict())

    def test_outlier_sample_does_not_change_verdict(self):
        base = jitter_payload()
        clean = [item for item in base["samples"] if item["value"] < 500]
        reports = reports_for(payload(samples=clean + [
            {"door": "D1", "value": 999, "sample_id": "wild"},
            {"door": "D2", "value": 1000, "sample_id": "wild"},
        ], events=base["events"], reviews=base["reviews"]))
        self.assertEqual(reports["D1"].status, "falsified")
        self.assertEqual(reports["D2"].status, "unresolved")


if __name__ == "__main__":
    unittest.main()
