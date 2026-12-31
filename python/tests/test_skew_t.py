from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from metprob import DailyExtremeDistribution, SkewTParams


class TestSkewTDistribution(unittest.TestCase):
    def test_symmetric_median_is_half(self) -> None:
        dist = SkewTParams(mu=10.0, sigma=1.2, gamma=1.0, nu=8.0)
        self.assertAlmostEqual(dist.cdf(10.0), 0.5, places=3)
        self.assertAlmostEqual(dist.cdf(28.0), 1.0, places=3)

    def test_positive_skew_increases_upper_tail_mass(self) -> None:
        sym = SkewTParams(mu=11.0, sigma=1.1, gamma=1.0, nu=6.5)
        right_skew = SkewTParams(mu=11.0, sigma=1.1, gamma=1.28, nu=6.5)
        self.assertGreater(right_skew.exceedance_prob(13.0), sym.exceedance_prob(13.0))

    def test_invalid_parameters_rejected(self) -> None:
        with self.assertRaises(ValueError):
            SkewTParams(mu=10.0, sigma=0.0, gamma=1.0, nu=6.0)
        with self.assertRaises(ValueError):
            SkewTParams(mu=10.0, sigma=1.0, gamma=1.0, nu=2.0)

    def test_response_deserialization(self) -> None:
        sample = {
            "schema_version": 1,
            "station": "RJTT",
            "target_local_date": "2027-01-01",
            "as_of_ms": 1798718400000,
            "valid_until_ms": 1798729200000,
            "provenance_sha256": "9b74c9897bac770ffc029102a200c5de",
            "distribution": {"family": "skew_t", "mu": 11.42, "sigma": 1.18, "gamma": 0.96, "nu": 6.5},
            "buckets": [
                {"label": "<= 10C", "lo": None, "hi": 10.5, "probability": 0.189},
                {"label": "11C", "lo": 10.5, "hi": 11.5, "probability": 0.342},
                {"label": ">= 12C", "lo": 11.5, "hi": None, "probability": 0.469},
            ],
        }
        parsed = DailyExtremeDistribution.from_dict(sample)
        self.assertEqual(parsed.station, "RJTT")
        self.assertAlmostEqual(sum(b.probability for b in parsed.buckets), 1.0, places=6)


if __name__ == "__main__":
    unittest.main()
