"""Command-line distribution & degree-day risk inspector (`python -m metprob.cli`)."""

from __future__ import annotations

import argparse
import os
from .client import MetProbClient
from .degree_days import evaluate_degree_day_risk
from .skew_t import SkewTParams

DEMO_STATIONS: dict[str, tuple[str, SkewTParams, float]] = {
    "RJTT": ("Tokyo Haneda", SkewTParams(mu=11.85, sigma=1.04, gamma=1.18, nu=6.5), 13.0),
    "EGLL": ("London Heathrow", SkewTParams(mu=8.74, sigma=1.09, gamma=1.04, nu=7.0), 10.5),
    "EIDW": ("Dublin Airport", SkewTParams(mu=7.88, sigma=1.02, gamma=1.01, nu=7.2), 9.5),
    "VHHH": ("Hong Kong Intl", SkewTParams(mu=18.10, sigma=1.35, gamma=1.16, nu=6.2), 20.0),
}


def format_station_summary(code: str, name: str, dist: SkewTParams, strike: float, base_temp: float) -> str:
    rep = evaluate_degree_day_risk(dist, base_temp=base_temp)
    p_strike = dist.exceedance_prob(strike)
    return (
        f"[{code}] {name} | Skew-t(mu={dist.mu:.2f}C, sigma={dist.sigma:.2f}C, gamma={dist.gamma:.2f}, nu={dist.nu:.1f})\n"
        f"  Quantiles : P10={rep.p10:.2f}C | P50={rep.p50:.2f}C | P90={rep.p90:.2f}C | P95={rep.p95:.2f}C\n"
        f"  Tail Risk : P(Tmax >= {strike:.1f}C) = {p_strike:.2%}\n"
        f"  HDD ({base_temp:.1f}C): E[HDD]={rep.expected_hdd:.3f} vs Point={rep.point_hdd:.3f} "
        f"(convexity +{rep.hdd_convexity_uplift:.3f})\n"
        f"  CDD ({base_temp:.1f}C): E[CDD]={rep.expected_cdd:.3f} vs Point={rep.point_cdd:.3f} "
        f"(convexity +{rep.cdd_convexity_uplift:.3f})"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="MetProb Skew-t & Degree-Day CLI Inspector")
    parser.add_argument("--station", default="VHHH", help="4-letter ICAO station code (default: VHHH)")
    parser.add_argument("--lead-days", type=int, default=1, help="Forecast lead days (0..3)")
    parser.add_argument("--strike", type=float, default=None, help="Upper-tail strike threshold in Celsius")
    parser.add_argument("--base-temp", type=float, default=18.0, help="HDD/CDD base temperature (default: 18.0C)")
    parser.add_argument("--offline-demo", action="store_true", help="Run calibrated offline station suite")
    args = parser.parse_args(argv)

    api_key = os.environ.get("METPROB_API_KEY")
    if not args.offline_demo and api_key:
        cli = MetProbClient(api_key=api_key)
        snap = cli.get_daily_max(args.station, lead_days=args.lead_days)
        strike = args.strike if args.strike is not None else snap.distribution.mu + 1.5
        print(format_station_summary(snap.station, snap.target_local_date, snap.distribution, strike, args.base_temp))
        return 0

    for code, (name, dist, default_strike) in DEMO_STATIONS.items():
        if not args.offline_demo and code != args.station.upper():
            continue
        strike = args.strike if args.strike is not None else default_strike
        print(format_station_summary(code, name, dist, strike, args.base_temp))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
