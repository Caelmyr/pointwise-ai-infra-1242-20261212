import unittest

from gatelen.matrix import CASES, cases


class TestMatrix(unittest.TestCase):
    def test_cases_returns_tuple(self):
        self.assertIsInstance(cases(), tuple)

    def test_matrix_is_non_empty(self):
        self.assertGreater(len(CASES), 0)

    def test_every_case_is_a_triple_of_ints(self):
        for case in CASES:
            self.assertEqual(len(case), 3)
            for value in case:
                self.assertIsInstance(value, int)

    def test_seeds_are_unique_and_dense(self):
        seeds = [seed for seed, _reported, _shift in CASES]
        self.assertEqual(seeds, list(range(len(CASES))))

    def test_matrix_is_deterministic(self):
        self.assertEqual(cases(), CASES)


if __name__ == "__main__":
    unittest.main()
