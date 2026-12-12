import unittest

from gatelen.jitter.service import mad, median, outliers, robust_center, summarize


class TestJitter(unittest.TestCase):
    def test_empty_values(self):
        self.assertIsNone(median([]))
        self.assertIsNone(robust_center([]))
        self.assertIsNone(mad([]))

    def test_upper_median_keeps_counts_integral(self):
        self.assertEqual(median([1, 2, 3, 4]), 3)
        self.assertEqual(median([1, 2, 3]), 2)

    def test_robust_center_ignores_wild_reading(self):
        values = [38, 39, 40, 40, 41, 999]
        self.assertLessEqual(abs(robust_center(values) - 40), 1)

    def test_robust_center_is_order_invariant(self):
        values = [3, 40, 41, 39, 1000, 38, 40]
        expected = robust_center(values)
        self.assertEqual(robust_center(list(reversed(values))), expected)
        self.assertEqual(robust_center(sorted(values)), expected)

    def test_robust_center_unmoved_by_one_outlier(self):
        values = list(range(30, 50))
        for outlier in (0, 500, 10**6):
            contaminated = values + [outlier]
            self.assertLessEqual(abs(robust_center(contaminated) - 40), 3)

    def test_outlier_detection_requires_three_samples(self):
        self.assertEqual(outliers([1, 100]), [])
        self.assertEqual(outliers([40, 40, 40]), [])

    def test_outlier_flagged_with_spread(self):
        found = outliers([40, 41, 39, 40, 500])
        self.assertEqual(found, [500])

    def test_summarize_reports_multiset_statistics(self):
        info = summarize([40, 40, 41, 39, 1000])
        self.assertEqual(info["n"], 5)
        self.assertEqual(info["min"], 39)
        self.assertEqual(info["max"], 1000)
        self.assertLessEqual(abs(info["center"] - 40), 1)


if __name__ == "__main__":
    unittest.main()
