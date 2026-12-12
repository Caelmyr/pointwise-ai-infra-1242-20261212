import unittest

from gatelen.diagnostics import bench, demo, demo_payload, fuzz, permutations, self_check


class TestDiagnostics(unittest.TestCase):
    def test_demo_documented_case(self):
        result = demo()
        self.assertEqual(result["baseline"], 40)
        self.assertEqual(result["event"], 120)
        self.assertEqual(result["review"]["D1"], 40)
        self.assertIsNone(result["review"]["D2"])
        self.assertEqual(result["door_permit"], {"D1": "open", "D2": "hold"})
        self.assertEqual(result["platform_hold"], ["closed", "closed"])

    def test_demo_d2_never_opens(self):
        result = demo()
        self.assertEqual(result["door_permit"]["D2"], "hold")
        self.assertEqual(result["platform_hold"][1], "closed")

    def test_permutations_are_bounded(self):
        produced = list(permutations(demo_payload(), limit=10))
        self.assertEqual(len(produced), 10)
        for candidate in produced:
            total = (len(candidate["samples"]) + len(candidate["events"])
                     + len(candidate["reviews"]))
            self.assertEqual(total, 15)

    def test_bench_reports_order_invariance(self):
        result = bench(iterations=5)
        self.assertTrue(result["order_invariant"])
        self.assertGreater(result["p95_seconds"], 0)

    def test_fuzz_ok(self):
        result = fuzz(trials=25, seed=7)
        self.assertTrue(result["ok"])
        self.assertEqual(result["failures"], [])

    def test_fuzz_is_deterministic(self):
        self.assertEqual(fuzz(trials=10, seed=3), fuzz(trials=10, seed=3))

    def test_self_check_all_green(self):
        result = self_check()
        self.assertTrue(result["ok"], result["checks"])


if __name__ == "__main__":
    unittest.main()
