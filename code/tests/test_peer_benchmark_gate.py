import unittest

from evidence.peer_benchmark import (
    BenchmarkContext,
    PeerBenchmarkAssessment,
    assess_peer_benchmark,
)


class PeerBenchmarkGateTests(unittest.TestCase):
    def test_allows_matching_goal_audience_and_measurement_window(self):
        client = BenchmarkContext("Cost per order", "New customers", 14)
        peer = BenchmarkContext(" cost PER order ", "new   customers", 14)

        self.assertEqual(
            assess_peer_benchmark(client, peer),
            PeerBenchmarkAssessment(allowed=True, mismatches=()),
        )

    def test_rejects_each_noncomparable_dimension(self):
        client = BenchmarkContext("Cost per order", "New customers", 14)
        peer = BenchmarkContext("Revenue per order", "Existing customers", 7)

        self.assertEqual(
            assess_peer_benchmark(client, peer),
            PeerBenchmarkAssessment(
                allowed=False,
                mismatches=("goal", "audience", "measurement_window"),
            ),
        )

    def test_requires_complete_context_and_positive_integer_window(self):
        with self.assertRaisesRegex(ValueError, "goal"):
            BenchmarkContext(" ", "New customers", 14)
        with self.assertRaisesRegex(ValueError, "audience"):
            BenchmarkContext("Cost per order", " ", 14)
        with self.assertRaisesRegex(ValueError, "positive integer"):
            BenchmarkContext("Cost per order", "New customers", 0)
        with self.assertRaisesRegex(ValueError, "positive integer"):
            BenchmarkContext("Cost per order", "New customers", True)


if __name__ == "__main__":
    unittest.main()
