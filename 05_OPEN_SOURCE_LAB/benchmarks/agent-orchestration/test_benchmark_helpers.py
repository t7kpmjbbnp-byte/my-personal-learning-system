import unittest
from run_benchmark import expected_plan, validate_plan, run_python_baseline

class BenchmarkHelperTests(unittest.TestCase):
    def test_synthetic_plan_matches_expected_schema(self):
        self.assertTrue(validate_plan(expected_plan()))
    def test_rejects_invalid_route_and_missing_approval(self):
        self.assertFalse(validate_plan(dict(expected_plan(), route="production-write")))
        self.assertFalse(validate_plan(dict(expected_plan(), requires_approval=False)))
    def test_baseline_preserves_plan_and_requires_approval(self):
        result = run_python_baseline()
        self.assertEqual(result["plan"], expected_plan())
        self.assertIs(result["approved"], True)

if __name__ == "__main__":
    unittest.main()
