"""Expected Heating/Cooling Degree-Day (HDD/CDD) & quantile risk integrators under Skew-t uncertainty."""

from __future__ import annotations

from dataclasses import dataclass
from .skew_t import SkewTParams


@dataclass(frozen=True)
class DegreeDayRiskReport:
    base_temp: float
    expected_hdd: float
    expected_cdd: float
    point_hdd: float
    point_cdd: float
    hdd_convexity_uplift: float
    cdd_convexity_uplift: float
    p10: float
    p50: float
    p90: float
    p95: float


def quantile(dist: SkewTParams, p: float, tol: float = 1e-4) -> float:
    """Invert Skew-t CDF via bisection to obtain the exact p-th temperature quantile."""
    if not 0.0 < p < 1.0:
        raise ValueError("quantile probability p must lie strictly in (0, 1)")
    lo = dist.mu - 14.0 * dist.sigma * max(1.0, 1.0 / dist.gamma)
    hi = dist.mu + 14.0 * dist.sigma * max(1.0, dist.gamma)
    for _ in range(42):
        mid = 0.5 * (lo + hi)
        if dist.cdf(mid, steps=400) < p:
            lo = mid
        else:
            hi = mid
        if (hi - lo) <= tol:
            break
    return 0.5 * (lo + hi)


def expected_cdd(dist: SkewTParams, base_temp: float = 18.0, steps: int = 800) -> float:
    """Compute E[max(0, X - base_temp)] via composite Simpson quadrature over [base_temp, upper]."""
    upper = dist.mu + 14.0 * dist.sigma * max(1.0, dist.gamma)
    if base_temp >= upper:
        return 0.0
    lower = max(base_temp, dist.mu - 14.0 * dist.sigma * max(1.0, 1.0 / dist.gamma))
    n = steps if steps % 2 == 0 else steps + 1
    h = (upper - lower) / n

    def integrand(x: float) -> float:
        return max(0.0, x - base_temp) * dist.pdf(x)

    acc = integrand(lower) + integrand(upper)
    for i in range(1, n):
        w = 4.0 if i % 2 == 1 else 2.0
        acc += w * integrand(lower + i * h)
    return max(0.0, acc * h / 3.0)


def expected_hdd(dist: SkewTParams, base_temp: float = 18.0, steps: int = 800) -> float:
    """Compute E[max(0, base_temp - X)] via composite Simpson quadrature over [lower, base_temp]."""
    lower = dist.mu - 14.0 * dist.sigma * max(1.0, 1.0 / dist.gamma)
    if base_temp <= lower:
        return 0.0
    upper = min(base_temp, dist.mu + 14.0 * dist.sigma * max(1.0, dist.gamma))
    n = steps if steps % 2 == 0 else steps + 1
    h = (upper - lower) / n

    def integrand(x: float) -> float:
        return max(0.0, base_temp - x) * dist.pdf(x)

    acc = integrand(lower) + integrand(upper)
    for i in range(1, n):
        w = 4.0 if i % 2 == 1 else 2.0
        acc += w * integrand(lower + i * h)
    return max(0.0, acc * h / 3.0)


def evaluate_degree_day_risk(dist: SkewTParams, base_temp: float = 18.0) -> DegreeDayRiskReport:
    """Compare true probabilistic E[HDD]/E[CDD] against naive deterministic point-forecast degree days."""
    e_hdd = expected_hdd(dist, base_temp=base_temp)
    e_cdd = expected_cdd(dist, base_temp=base_temp)
    pt_hdd = max(0.0, base_temp - dist.mu)
    pt_cdd = max(0.0, dist.mu - base_temp)
    return DegreeDayRiskReport(
        base_temp=base_temp,
        expected_hdd=e_hdd,
        expected_cdd=e_cdd,
        point_hdd=pt_hdd,
        point_cdd=pt_cdd,
        hdd_convexity_uplift=e_hdd - pt_hdd,
        cdd_convexity_uplift=e_cdd - pt_cdd,
        p10=quantile(dist, 0.10),
        p50=quantile(dist, 0.50),
        p90=quantile(dist, 0.90),
        p95=quantile(dist, 0.95),
    )
