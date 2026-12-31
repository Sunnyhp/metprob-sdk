"""Example: Compute upper-tail temperature exceedance risk across ICAO stations."""

from __future__ import annotations

import os
from metprob import MetProbClient, SkewTParams


def run_offline_demo() -> None:
    stations = [
        ("RJTT", "Tokyo Haneda", SkewTParams(mu=11.85, sigma=1.04, gamma=1.18, nu=6.5), 13.0),
        ("EGLL", "London Heathrow", SkewTParams(mu=8.74, sigma=1.09, gamma=1.04, nu=7.0), 10.5),
        ("EIDW", "Dublin Airport", SkewTParams(mu=7.88, sigma=1.02, gamma=1.01, nu=7.2), 9.5),
        ("VHHH", "Hong Kong Intl", SkewTParams(mu=20.31, sigma=1.15, gamma=0.93, nu=6.2), 22.0),
    ]
    print("MetProb Local Skew-t Tail Exceedance Demo")
    print("-" * 56)
    for code, name, dist, strike in stations:
        p = dist.exceedance_prob(strike)
        print(f"{code} ({name:16s}) | mu={dist.mu:5.2f}C | P(Tmax >= {strike:4.1f}C) = {p:6.2%}")


if __name__ == "__main__":
    api_key = os.environ.get("METPROB_API_KEY")
    if api_key:
        cli = MetProbClient(api_key=api_key)
        snap = cli.get_daily_max("RJTT", lead_days=1)
        print(f"Live RJTT {snap.target_local_date}: mu={snap.distribution.mu:.2f}C")
    else:
        run_offline_demo()
