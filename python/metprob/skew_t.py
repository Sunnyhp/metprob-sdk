"""Fernandez-Steel (1998) Skew-t density and numerical CDF / exceedance utilities."""

from __future__ import annotations

from dataclasses import dataclass
import math


def _student_t_pdf(z: float, nu: float) -> float:
    log_norm = (
        math.lgamma((nu + 1.0) * 0.5)
        - math.lgamma(nu * 0.5)
        - 0.5 * math.log(nu * math.pi)
    )
    return math.exp(log_norm - 0.5 * (nu + 1.0) * math.log1p((z * z) / nu))


@dataclass(frozen=True)
class SkewTParams:
    """Four-parameter Fernandez-Steel Skew-t distribution returned by MetProb."""

    mu: float
    sigma: float
    gamma: float
    nu: float

    def __post_init__(self) -> None:
        if self.sigma <= 0 or self.gamma <= 0 or self.nu <= 2.0:
            raise ValueError("Invalid Skew-t parameters: require sigma > 0, gamma > 0, nu > 2")

    def pdf(self, x: float) -> float:
        """Evaluate probability density f(x | mu, sigma, gamma, nu)."""
        z = (x - self.mu) / self.sigma
        scale = 2.0 / (self.sigma * (self.gamma + 1.0 / self.gamma))
        scaled_z = z / self.gamma if z >= 0.0 else z * self.gamma
        return scale * _student_t_pdf(scaled_z, self.nu)

    def cdf(self, x: float, steps: int = 800) -> float:
        """Evaluate cumulative probability P(X <= x) via composite Simpson quadrature."""
        lower = self.mu - 14.0 * self.sigma * max(1.0, 1.0 / self.gamma)
        upper = self.mu + 14.0 * self.sigma * max(1.0, self.gamma)
        if x <= lower:
            return 0.0
        if x >= upper:
            return 1.0
        n = steps if steps % 2 == 0 else steps + 1
        h = (x - lower) / n
        acc = self.pdf(lower) + self.pdf(x)
        for i in range(1, n):
            w = 4.0 if i % 2 == 1 else 2.0
            acc += w * self.pdf(lower + i * h)
        return min(1.0, max(0.0, acc * h / 3.0))

    def exceedance_prob(self, threshold: float) -> float:
        """Return upper-tail exceedance probability P(X >= threshold)."""
        return 1.0 - self.cdf(threshold)
