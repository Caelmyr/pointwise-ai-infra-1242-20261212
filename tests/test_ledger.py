import unittest

from gatelen.ledger.service import Ledger
from gatelen.intake.service import parse_upload
from tests.support import DOORS, jitter_payload, payload


def ingest(*uploads):
    ledger = Ledger(DOORS)
    for upload in uploads:
        accepted, _ = parse_upload(upload, DOORS)
        ledger.apply(accepted)
    return ledger


class TestLedger(unittest.TestCase):
    def test_empty_ledger(self):
        state = Ledger(DOORS).state()
        self.assertEqual(state.counts(), {"samples": 0, "events": 0, "reviews": 0})

    def test_duplicate_identifier_keeps_largest(self):
        ledger = ingest(payload(samples=[{"door": "D1", "value": 40, "sample_id": "s"},
                                         {"door": "D1", "value": 42, "sample_id": "s"}]))
        self.assertEqual(ledger.state().samples, (("D1", "s", 42),))

    def test_duplicate_delivery_is_idempotent(self):
        upload = payload(samples=[{"door": "D1", "value": 40, "sample_id": "s"}])
        once = ingest(upload)
        twice = ingest(upload, upload, upload)
        self.assertEqual(once.state(), twice.state())

    def test_order_independence(self):
        upload = jitter_payload()
        forward = ingest(upload).state()
        reversed_upload = {key: list(reversed(value)) for key, value in upload.items()}
        self.assertEqual(forward, ingest(reversed_upload).state())

    def test_same_multiset_from_different_batches(self):
        a = payload(samples=[{"door": "D1", "value": 40, "sample_id": "a"},
                             {"door": "D1", "value": 41, "sample_id": "b"}])
        b = payload(samples=[{"door": "D1", "value": 41, "sample_id": "b"}])
        c = payload(samples=[{"door": "D1", "value": 40, "sample_id": "a"}])
        self.assertEqual(ingest(a).state(), ingest(b, c).state())

    def test_anonymous_records_preserve_multiplicity(self):
        ledger = ingest(payload(samples=[{"door": "D1", "value": 40},
                                         {"door": "D1", "value": 40}]))
        self.assertEqual(ledger.state().samples, (("D1", "", 40), ("D1", "", 40)))

    def test_anonymous_records_are_order_invariant(self):
        one = ingest(payload(samples=[{"door": "D1", "value": 40},
                                      {"door": "D1", "value": 41}]))
        two = ingest(payload(samples=[{"door": "D1", "value": 41},
                                      {"door": "D1", "value": 40}]))
        self.assertEqual(one.state(), two.state())

    def test_snapshot_round_trip(self):
        ledger = ingest(jitter_payload())
        snapshot = ledger.snapshot()
        rebuilt = Ledger.from_snapshot(snapshot, DOORS)
        self.assertEqual(ledger.state(), rebuilt.state())
        self.assertEqual(rebuilt.snapshot(), snapshot)

    def test_snapshot_rejects_tampering(self):
        snapshot = ingest(jitter_payload()).snapshot()
        snapshot["ledger"]["samples"][0]["value"] += 1
        with self.assertRaises(ValueError):
            Ledger.from_snapshot(snapshot, DOORS)

    def test_snapshot_rejects_malformed(self):
        with self.assertRaises(ValueError):
            Ledger.from_snapshot({"digest": "x"}, DOORS)

    def test_digest_changes_with_state(self):
        base = ingest(jitter_payload())
        more = ingest(jitter_payload(),
                      payload(samples=[{"door": "D2", "value": 41, "sample_id": "z"}]))
        self.assertNotEqual(base.snapshot()["digest"], more.snapshot()["digest"])

    def test_door_isolation(self):
        ledger = ingest(payload(samples=[{"door": "D1", "value": 40, "sample_id": "a"},
                                         {"door": "D2", "value": 90, "sample_id": "b"}]))
        state = ledger.state()
        self.assertEqual(state.samples_for("D1"), [40])
        self.assertEqual(state.samples_for("D2"), [90])


if __name__ == "__main__":
    unittest.main()
