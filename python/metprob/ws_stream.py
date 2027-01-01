"""Real-time WebSocket posterior stream protocol models, frame decoder, and reconnect backoff."""

from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any, AsyncIterator, Iterable

from .skew_t import SkewTParams

DEFAULT_WS_URL = "wss://stream.metprob.com/v1/ws"
VALID_CHANNELS = frozenset({"posterior_update", "metar_observation"})


@dataclass(frozen=True)
class PosteriorUpdateEvent:
    """Incremental Skew-t posterior update pushed within 500ms of new station/NWP data."""

    station: str
    target_local_date: str
    trigger_source: str
    as_of_ms: int
    available_ms: int
    provenance_sha256: str
    distribution: SkewTParams


@dataclass(frozen=True)
class MetarObservationEvent:
    """Normalized sub-hourly ICAO METAR / SPECI temperature observation frame."""

    station: str
    observed_ms: int
    received_ms: int
    temp_c: float
    dewpoint_c: float | None
    report_type: str
    raw_metar: str


@dataclass(frozen=True)
class HeartbeatFrame:
    server_ms: int


StreamFrame = PosteriorUpdateEvent | MetarObservationEvent | HeartbeatFrame


@dataclass(frozen=True)
class ExponentialBackoffPolicy:
    """Bounded exponential reconnect schedule for 24/7 WebSocket consumers."""

    initial_delay_ms: int = 250
    max_delay_ms: int = 8_000
    multiplier: float = 2.0

    def delay_ms_for_attempt(self, attempt: int) -> int:
        if attempt < 0:
            raise ValueError("attempt must be >= 0")
        raw = self.initial_delay_ms * (self.multiplier ** attempt)
        return min(self.max_delay_ms, max(self.initial_delay_ms, int(round(raw))))


def build_subscribe_frame(
    stations: Iterable[str],
    channels: Iterable[str] = ("posterior_update", "metar_observation"),
) -> str:
    station_list = [s.strip().upper() for s in stations if s and s.strip()]
    if not station_list:
        raise ValueError("stations must contain at least one ICAO identifier")
    channel_list = [c.strip() for c in channels if c and c.strip()]
    unknown = [c for c in channel_list if c not in VALID_CHANNELS]
    if not channel_list or unknown:
        raise ValueError(f"Unsupported stream channel(s): {unknown}")
    return json.dumps(
        {
            "op": "subscribe",
            "stations": station_list,
            "channels": channel_list,
        },
        separators=(",", ":"),
    )


def decode_stream_frame(raw: str | bytes) -> StreamFrame:
    payload: dict[str, Any] = json.loads(
        raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else raw
    )
    channel = payload.get("channel") or payload.get("type")
    if channel == "posterior_update":
        as_of_ms = int(payload["as_of_ms"])
        available_ms = int(payload.get("available_ms", as_of_ms))
        if available_ms < as_of_ms:
            raise ValueError("Look-ahead violation: available_ms cannot precede as_of_ms")
        sha = str(payload["provenance_sha256"]).strip().lower()
        if len(sha) < 16:
            raise ValueError("Invalid provenance_sha256 digest")
        d = payload["distribution"]
        return PosteriorUpdateEvent(
            station=str(payload["station"]).upper(),
            target_local_date=str(payload["target_local_date"]),
            trigger_source=str(payload.get("trigger_source", "metar")),
            as_of_ms=as_of_ms,
            available_ms=available_ms,
            provenance_sha256=sha,
            distribution=SkewTParams(
                mu=float(d["mu"]),
                sigma=float(d["sigma"]),
                gamma=float(d["gamma"]),
                nu=float(d["nu"]),
            ),
        )
    if channel == "metar_observation":
        dew = payload.get("dewpoint_c")
        return MetarObservationEvent(
            station=str(payload["station"]).upper(),
            observed_ms=int(payload["observed_ms"]),
            received_ms=int(payload["received_ms"]),
            temp_c=float(payload["temp_c"]),
            dewpoint_c=None if dew is None else float(dew),
            report_type=str(payload.get("report_type", "METAR")),
            raw_metar=str(payload.get("raw_metar", "")),
        )
    if channel in ("heartbeat", "pong"):
        return HeartbeatFrame(server_ms=int(payload.get("server_ms", 0)))
    raise ValueError(f"Unrecognized WebSocket frame channel: {channel!r}")


async def stream_posterior_updates(
    api_key: str,
    stations: Iterable[str],
    ws_url: str = DEFAULT_WS_URL,
) -> AsyncIterator[StreamFrame]:
    """Async WebSocket stream generator (requires optional `websockets` package)."""
    try:
        import websockets  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Install optional `websockets` package (`pip install websockets`) for live WS streaming"
        ) from exc

    sub_msg = build_subscribe_frame(stations)
    headers = {"Authorization": f"Bearer {api_key.strip()}"}
    async with websockets.connect(ws_url, additional_headers=headers, ping_interval=15) as ws:
        await ws.send(sub_msg)
        async for msg in ws:
            yield decode_stream_frame(msg)
