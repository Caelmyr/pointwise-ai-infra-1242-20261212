import unittest

from gatelen.baseline.service import resolve_baseline, tolerance_for
from gatelen.util import ValidationError
from tests.support import DOORS


class TestBaseline(unittest.TestCase):
    def test_default_baseline_applies_to_every_door(self):
        baseline = resolve_baseline(None, DOORS)
        self.assertEqual(baseline.for_door("D1"), 40)
        self.assertEqual(baseline.for_door("D2"), 40)

    def test_scalar_baseline(self):
        baseline = resolve_baseline(55, DOORS)
        self.assertEqual(baseline.as_dict(), {"D1": 55, "D2": 55})

    def test_per_door_baseline(self):
        baseline = resolve_baseline({"D1": 40, "D2": 60}, DOORS)
        self.assertEqual(baseline.for_door("D1"), 40)
        self.assertEqual(baseline.for_door("D2"), 60)

    def test_per_door_baseline_must_cover_all_doors(self):
        with self.assertRaises(ValidationError):
            resolve_baseline({"D1": 40}, DOORS)

    def test_baseline_rejects_unknown_door(self):
        with self.assertRaises(ValidationError):
            resolve_baseline({"D1": 40, "D2": 40, "D9": 1}, DOORS)

    def test_baseline_rejects_negative(self):
        with self.assertRaises(ValidationError):
            resolve_baseline(-1, DOORS)

    def test_tolerance_is_bounded(self):
        self.assertEqual(tolerance_for(40), 4)
        self.assertGreaterEqual(tolerance_for(3), 1)
        self.assertLessEqual(tolerance_for(1000), 10)

    def test_baseline_is_order_stable(self):
        self.assertEqual(
            resolve_baseline({"D1": 40, "D2": 60}, DOORS).as_dict(),
            resolve_baseline({"D2": 60, "D1": 40}, DOORS).as_dict(),
        )


if __name__ == "__main__":
    unittest.main()
