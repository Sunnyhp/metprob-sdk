"""Typed HTTP client for the MetProb REST v1 API."""

from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .skew_t import SkewTParams


@dataclass(frozen=True)
class ProbabilityBucket:
    label: str
    lo: float | None
    hi: float | None
    probability: float


@dataclass(frozen=True)
class DailyExtremeDistribution:
    station: str
    target_local_date: str
    as_of_ms: int
    valid_until_ms: int
    provenance_sha256: str
    distribution: SkewTParams
    buckets: tuple[ProbabilityBucket, ...]

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "DailyExtremeDistribution":
        d = payload["distribution"]
        buckets = tuple(
            ProbabilityBucket(
                label=str(b["label"]),
                lo=None if b.get("lo") is None else float(b["lo"]),
                hi=None if b.get("hi") is None else float(b["hi"]),
                probability=float(b["probability"]),
            )
            for b in payload.get("buckets", [])
        )
        return cls(
            station=str(payload["station"]),
            target_local_date=str(payload["target_local_date"]),
            as_of_ms=int(payload["as_of_ms"]),
            valid_until_ms=int(payload["valid_until_ms"]),
            provenance_sha256=str(payload["provenance_sha256"]),
            distribution=SkewTParams(
                mu=float(d["mu"]),
                sigma=float(d["sigma"]),
                gamma=float(d["gamma"]),
                nu=float(d["nu"]),
            ),
            buckets=buckets,
        )


class MetProbClient:
    """Zero-dependency standard-library client for https://api.metprob.com/v1."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.metprob.com/v1",
        timeout_secs: float = 5.0,
    ) -> None:
        if not api_key or not api_key.strip():
            raise ValueError("api_key must be non-empty")
        self._api_key = api_key.strip()
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_secs

    def get_daily_max(
        self,
        station: str,
        lead_days: int = 1,
        step: float = 1.0,
    ) -> DailyExtremeDistribution:
        qs = urlencode({"station": station.upper(), "lead_days": lead_days, "step": step})
        req = Request(
            f"{self._base_url}/distributions/daily-max?{qs}",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Accept": "application/json",
                "User-Agent": "metprob-python/0.1.2",
            },
        )
        with urlopen(req, timeout=self._timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        return DailyExtremeDistribution.from_dict(payload)
