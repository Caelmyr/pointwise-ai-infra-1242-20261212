import unittest

from gatelen.intake.service import parse_upload
from gatelen.util import ValidationError
from tests.support import DOORS, payload


class TestIntake(unittest.TestCase):
    def test_accepts_valid_records(self):
        accepted, rejected = parse_upload(
            payload(
                samples=[{"door": "D1", "value": 40, "sample_id": "s1"}],
                events=[{"door": "D1", "value": 120, "event_id": "e1"}],
                reviews=[{"door": "D1", "value": 40, "review_id": "r1"}],
            ),
            DOORS,
        )
        self.assertEqual(rejected, [])
        self.assertEqual(len(accepted["samples"]), 1)
        self.assertEqual(len(accepted["events"]), 1)
        self.assertEqual(len(accepted["reviews"]), 1)

    def test_rejects_non_integer_count(self):
        _, rejected = parse_upload(payload(samples=[{"door": "D1", "value": "40"}]), DOORS)
        self.assertEqual(len(rejected), 1)
        self.assertIn("integer", rejected[0]["reason"])

    def test_rejects_boolean_count(self):
        _, rejected = parse_upload(payload(samples=[{"door": "D1", "value": True}]), DOORS)
        self.assertEqual(len(rejected), 1)

    def test_rejects_negative_and_huge_counts(self):
        _, rejected = parse_upload(
            payload(samples=[{"door": "D1", "value": -1},
                             {"door": "D1", "value": 10**9}]),
            DOORS,
        )
        self.assertEqual(len(rejected), 2)

    def test_rejects_unknown_door(self):
        _, rejected = parse_upload(payload(events=[{"door": "D9", "value": 120}]), DOORS)
        self.assertEqual(len(rejected), 1)
        self.assertIn("unknown door", rejected[0]["reason"])

    def test_rejects_non_object_payload(self):
        with self.assertRaises(ValidationError):
            parse_upload([], DOORS)

    def test_rejects_unknown_fields(self):
        with self.assertRaises(ValidationError):
            parse_upload({"samples": [], "extra": 1}, DOORS)

    def test_bad_records_do_not_block_good_ones(self):
        accepted, rejected = parse_upload(
            payload(samples=[{"door": "D1", "value": 40},
                             {"door": "D1", "value": None}]),
            DOORS,
        )
        self.assertEqual(len(accepted["samples"]), 1)
        self.assertEqual(len(rejected), 1)

    def test_accepts_empty_upload(self):
        accepted, rejected = parse_upload({}, DOORS)
        self.assertEqual(rejected, [])
        self.assertEqual(accepted, {"samples": [], "events": [], "reviews": []})


if __name__ == "__main__":
    unittest.main()
