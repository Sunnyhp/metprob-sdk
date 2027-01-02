from __future__ import annotations

import io
import os
import sys
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from metprob.cli import main as cli_main
from metprob.degree_days import evaluate_degree_day_risk, expected_cdd, expected_hdd, quantile
from metprob.skew_t import SkewTParams


class TestDegreeDaysAndQuantiles(unittest.TestCase):
    def test_jensens_inequality_at_threshold(self) -> None:
        # When location mu == base_temp (18.0C), naive deterministic CDD/HDD are 0.0,
        # whereas true expected CDD and HDD under dispersion are strictly positive (~0.55 - 0.75C).
        dist = SkewTParams(mu=18.0, sigma=1.35, gamma=1.18, nu=6.2)
        rep = evaluate_degree_day_risk(dist, base_temp=18.0)
        self.assertEqual(rep.point_cdd, 0.0)
        self.assertEqual(rep.point_hdd, 0.0)
        self.assertGreater(rep.expected_cdd, 0.55)
        self.assertGreater(rep.expected_hdd, 0.35)
        # Positive right skew (gamma = 1.18 > 1) yields E[CDD] > E[HDD] at x0 = mu
        self.assertGreater(rep.expected_cdd, rep.expected_hdd)

    def test_quantile_inversion_accuracy_and_ordering(self) -> None:
        dist = SkewTParams(mu=11.85, sigma=1.04, gamma=1.18, nu=6.5)
        q10 = quantile(dist, 0.10)
        q50 = quantile(dist, 0.50)
        q90 = quantile(dist, 0.90)
        q95 = quantile(dist, 0.95)
        self.assertLess(q10, q50)
        self.assertLess(q50, q90)
        self.assertLess(q90, q95)
        self.assertAlmostEqual(dist.cdf(q90), 0.90, places=2)

    def test_deep_in_the_money_hdd_approaches_linear(self) -> None:
        cold = SkewTParams(mu=5.0, sigma=0.8, gamma=1.0, nu=8.0)
        self.assertAlmostEqual(expected_hdd(cold, base_temp=18.0), 13.0, places=2)
        self.assertLess(expected_cdd(cold, base_temp=18.0), 1e-4)

    def test_cli_offline_demo_runs_cleanly(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["--offline-demo", "--base-temp", "18.0"])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("[RJTT] Tokyo Haneda", out)
        self.assertIn("convexity +", out)


if __name__ == "__main__":
    unittest.main()
