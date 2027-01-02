"""MetProb Python SDK — Calibrated Probabilistic Weather & Atmospheric Risk API."""

from .client import DailyExtremeDistribution, MetProbClient, ProbabilityBucket
from .degree_days import (
    DegreeDayRiskReport,
    evaluate_degree_day_risk,
    expected_cdd,
    expected_hdd,
    quantile,
)
from .skew_t import SkewTParams
from .ws_stream import (
    ExponentialBackoffPolicy,
    HeartbeatFrame,
    MetarObservationEvent,
    PosteriorUpdateEvent,
    build_subscribe_frame,
    decode_stream_frame,
    stream_posterior_updates,
)

__all__ = [
    "DailyExtremeDistribution",
    "DegreeDayRiskReport",
    "ExponentialBackoffPolicy",
    "HeartbeatFrame",
    "MetProbClient",
    "MetarObservationEvent",
    "PosteriorUpdateEvent",
    "ProbabilityBucket",
    "SkewTParams",
    "build_subscribe_frame",
    "decode_stream_frame",
    "evaluate_degree_day_risk",
    "expected_cdd",
    "expected_hdd",
    "quantile",
    "stream_posterior_updates",
]
__version__ = "0.1.4"
